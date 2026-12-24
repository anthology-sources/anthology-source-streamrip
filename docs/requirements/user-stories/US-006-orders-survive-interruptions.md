# US-006: Orders survive interruptions

**Use case:** [UC-003 Download tracks into the imports volume](../use-cases/UC-003-download-tracks.md)

> **As** an Anthology user who ordered music,
> **I want** my order to continue by itself after an interruption, or to stop cleanly when I cancel it,
> **so that** I never have to order again or tidy up.

## Acceptance criteria

1. **Restart**
   - **Given** four of ten tracks are done and one is half downloaded,
   - **when** the service restarts,
   - **then** the order continues, and the four finished tracks are not downloaded again.
2. **Rate limit**
   - **Given** Tidal limits the requests,
   - **when** my order runs,
   - **then** it waits and continues by itself, and no track fails for this reason.
3. **Login lost**
   - **Given** the session ends during the order,
   - **when** an admin logs in again,
   - **then** the order continues by itself.
4. **Short outage**
   - **Given** the connection breaks once during a track,
   - **when** it is back,
   - **then** the track is downloaded again without my help.
5. **Cancel**
   - **Given** seven of ten tracks are done and one is half downloaded,
   - **when** I cancel the order,
   - **then** the seven finished files stay, and nothing remains of the unfinished one.

6. **Cancel while waiting**
   - **Given** my order waits for a login,
   - **when** I cancel it and an admin logs in afterwards,
   - **then** nothing more is downloaded for it.

## Requirements

Change `tidal-source-service`:

- `downloads` – Restart (criterion 1)
- `downloads` – Waiting tasks (criteria 2, 3)
- `service` – Rate limits (criterion 2)
- `downloads` – Failed tracks (criterion 4)
- `downloads` – Cancel (criteria 5, 6)
