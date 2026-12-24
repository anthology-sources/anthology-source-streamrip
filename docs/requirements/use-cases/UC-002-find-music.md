# UC-002: Find music on Tidal

- **Goal:** a user finds an album, track or playlist on Tidal and sees which tracks it contains and in which quality they are available.
- **Primary actor:** an Anthology user who may order music.
- **Supporting actors:** the core, which passes requests on and adds what the library already has; Tidal.
- **Scope:** search and links. Whether something is downloaded is decided later (UC-003).

## Preconditions

- The service is logged in (UC-001).

## Trigger

The user searches for a text or pastes a link.

## Main flow

1. The core passes the search text and the wanted kinds to the service.
2. The service searches Tidal and answers with a page of results, each with title, artist and offered quality.
3. The user opens a result. The core asks the service to resolve it.
4. The service answers with the item and all its tracks in order, each with ISRC, duration and offered quality.
5. The core compares the tracks with the library and shows them to the user.

## Alternative flows

- **A1 – Link pasted:** the core sends the link instead of a result; the flow continues with step 4.
- **A2 – Link the service cannot handle:** the service refuses it as unsupported.
- **A3 – Item no longer exists:** the service answers that it was not found.
- **A4 – Tracks not available for the account:** they are part of the answer, without an offered quality.
- **A5 – Tidal limits the requests:** the service answers with the limit and when to try again.
- **A6 – Tidal slow or unreachable:** the service answers with an error before the core gives up waiting.
- **A7 – Logged out:** the service answers that a login is required.

## Postconditions

- **Success:** the user sees the tracks with the quality they can really get.
- **Guarantee:** nothing was downloaded or written.

## Derived requirements

Change `tidal-source-service`:

- `catalogue` – Search
- `catalogue` – Links
- `catalogue` – Resolved tracks
- `catalogue` – Honest offered quality
- `catalogue` – Answers in time
- `service` – Rate limits
