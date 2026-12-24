# Design

## Context

See `proposal.md` for the motivation. What shapes the approach is how streamrip 2.1.0 works. It is written for a command line with one user, not for a service:

- Its downloads block the event loop, check neither status nor size, and hide errors (#8).
- Its login functions drop the expiry of the link and do not say why something failed (#1).
- Its Tidal search loses single hits and has no pages (#6).
- It logs the device code and decrypts encrypted streams (#7, #4).

On the other side, the core repeats a request for missing tracks if a task is unknown, waits ten seconds for an answer, and imports whatever has a final name.

## Goals / Non-Goals

**Goals:** a service that follows the contract exactly, never hands over an incomplete file and needs no attention after the login.

**Non-Goals:** other providers (the adapter boundary allows them later), resuming in the middle of a file, a user interface.

## Decisions

These decisions fill what the contract leaves open. They are proposals until this change is approved.

### 1. How much of streamrip is used

The adapter uses streamrip's `TidalClient` for sessions, API requests, metadata and stream addresses, and its tagger for tags and covers. It does not use its download classes (`Track`, `fast_async_download`), its database or its configuration file.

- The service sends the three OAuth requests itself, with streamrip's client data, and reads the answers with their HTTP status. streamrip's `_api_post` drops the status, which is needed to tell a refusal from a temporary failure.
- streamrip's log is switched off: it contains the device code and whole answers (#7). Its errors arrive as exceptions.
- The adapter reads the manifest before it accepts a stream, and refuses encrypted ones.
- streamrip is pinned to an exact version, since the adapter relies on internal functions. An upgrade is a deliberate change.
- All use of streamrip is in `adapter/`; the other packages only see the adapter's own types and errors.

*Alternative:* streamrip's `rip` command. Rejected: `AGENTS.md` forbids it, and it reports neither progress nor reasons.

### 2. Quality

Offered are `flac_cd` and `aac_320`. A missing quality falls back to the next lower one, because the core orders by the offered quality and checks every file after the download anyway. An encrypted stream fails instead of falling back, so that nobody gets a worse file without a reason.

*Alternative:* let the track fail if the exact quality is missing. Rejected: an album would stay incomplete because of one AAC track.

### 3. Unavailable tracks are listed

They appear with `offered` `null`; the core accepts this. If ordered, they fail with a reason. Leaving them out would make an album look complete although it is not.

### 4. State

The state volume `/data/state` holds the session and one JSON file per task, written under a temporary name and then renamed. There is only one process and few tasks, so a database is not needed.

An interrupted track starts again from its beginning: tracks are small, and stream addresses are valid only for a short time.

*Alternative:* forget tasks at a restart and let the core ask again. The core can handle that, but the rule that downloads are restartable (`AGENTS.md`) and the result of an ended task would then depend on it.

### 5. Limits

| Setting | Default | Allowed |
|---|---|---|
| Requests to the API per minute | 60 (as streamrip) | 1–60 |
| Tracks at the same time | 1 | 1–4 |
| Attempts per track | 3 | fixed |
| Pauses between attempts | 5 s, 30 s | fixed |
| Time without data until an attempt fails | 30 s | fixed |
| Ended tasks readable | 24 h | fixed (contract: at least 1 h) |

The defaults are careful on purpose: a blocked account is worse than a slow order.

The service counts the requests itself, over any 60 seconds and including those of the login. streamrip's limiter would allow up to twice as many in the first minute, so it is switched off.

A playlist of more than about 5,800 tracks needs more requests than a minute allows and is refused with a message. The core waits ten seconds for an answer, so it could not be read piece by piece either.

### 6. Cover

The front cover is embedded with up to 1280 pixels, the largest size that streamrip offers for Tidal. The core reads embedded covers on import and ranks them itself, so no separate image files are written.

### 7. Logout is local

streamrip has no function to revoke a session at Tidal, so the logout deletes the local session only. The contract allows this. The README says so.

If the stored session cannot be deleted, the logout answers with `logout_incomplete`, so that the core keeps it outstanding and repeats it (anthology-music/anthology#56). If the service restarts before a repetition succeeds, it loads the session that is still stored and is logged in until the core's next logout.

### 8. Test data for development

`python -m anthology_source_streamrip --fake` serves fictional music without contacting Tidal, so the service can be tried with a real core. It reports the source `fake`, so that nothing from it passes as music from Tidal in a library. It is an argument and not a setting, so that no installation gets it by accident.

### 9. Tests

Tests replace the adapter or the HTTP layer below streamrip; no test contacts Tidal. Test audio is generated. As in the core, a test names the scenarios it proves with `@pytest.mark.scenario("<spec> > <requirement> > <scenario>")`.

The contract tests use pydantic models written from the contract until the core publishes a schema (#2).

## Risks / Trade-offs

- **Tidal changes its private API:** the service fails until streamrip is updated. The adapter reports `upstream_failed` and a message.
- **Internal functions of streamrip:** pinned version, and tests of the adapter against recorded, anonymised answers.
- **Terms of service:** users are responsible for their use (README). The service respects limits and does not circumvent protection.
- **Old dependencies of streamrip** (for example Pillow below 11 and pytest-asyncio below 0.22): overridden with current versions in `pyproject.toml`; a test imports the parts we use.

## Open Questions

- #3: the contract has no server-sent events. This change relies on polling and removes them from `README.md` and `AGENTS.md`.
