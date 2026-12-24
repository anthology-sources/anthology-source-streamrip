# US-008: See why Tidal is not available

**Use case:** [UC-004 Install and operate the service](../use-cases/UC-004-operate-service.md)

> **As** an admin of an Anthology installation,
> **I want** the service to say what is wrong with it,
> **so that** I can fix it without reading its code.

## Acceptance criteria

1. **Login missing**
   - **Given** no account is connected,
   - **when** the core asks for the health,
   - **then** the answer says that the service is logged out.
2. **Rate limit**
   - **Given** Tidal limits the requests,
   - **when** the core asks for the health,
   - **then** the answer names the time until which the limit lasts.
3. **Tidal unreachable**
   - **Given** Tidal could not be reached at the last attempt,
   - **when** the core asks for the health,
   - **then** the answer says so, and the account stays connected.
4. **Volume not writable**
   - **Given** the imports volume is missing or read-only,
   - **when** the core asks for the health,
   - **then** the answer names the problem.
5. **Always an answer**
   - **Given** downloads are running,
   - **when** the core asks for the health,
   - **then** the answer comes within one second.

## Requirements

Change `tidal-source-service`:

- `service` – Health (criteria 1–3, 5)
- `service` – Container (criterion 4)

## Notes

- How the app shows the state is specified in the core (core spec `sources`, Source status).
