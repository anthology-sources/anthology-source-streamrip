# UC-003: Download tracks into the imports volume

- **Goal:** the ordered tracks lie complete and tagged in the order's folder, so that the core can import them.
- **Primary actor:** the core, on behalf of a user who ordered music.
- **Supporting actor:** Tidal.
- **Scope:** the order's folder below `/data/imports`. The import and the library belong to the core.

## Preconditions

- The service is logged in (UC-001), and the tracks were resolved (UC-002).
- The shared imports volume is mounted and writable.

## Trigger

The core requests a download with tracks, a quality and a target folder.

## Main flow

1. The service checks the request, stores a task and answers with its ID.
2. For each track, the service asks Tidal for the stream in the wanted quality.
3. It downloads the track under a temporary name in the target folder and reports the progress.
4. It checks that the file is complete, writes the tags and the cover, and renames it to its final name.
5. When all tracks have ended, the task ends. The core reads the result and imports the files.

## Alternative flows

- **A1 – Quality not available:** the service takes the next lower one that the track has.
- **A2 – Track not available or encrypted:** the item fails with a message; the other tracks continue.
- **A3 – Temporary error:** the service tries again a limited number of times, then the item fails.
- **A4 – Rate limit:** the task waits and continues by itself.
- **A5 – Session lost or logged out:** the task waits and continues after the next login.
- **A6 – Service restarted:** the task continues; finished tracks stay, an interrupted track starts again.
- **A7 – Order cancelled:** the service stops, deletes the unfinished file and keeps the finished ones.
- **A8 – Target outside the imports volume:** the request is refused.
- **A9 – Disk full or not writable:** the item fails with a message; its unfinished file is deleted.

## Postconditions

- **Success:** one complete, tagged file per track lies in the target folder.
- **Guarantee:** a file with a final name is always complete, and nothing was written outside the target folder except the service's own state.

## Acceptance criteria

1. **Given** a resolved album, **when** it is ordered, **then** each available track lies in the target folder as one complete, tagged file, and the core can import them (US-005).
2. **Given** tracks that cannot be delivered, **when** the order ends, **then** each of them has a reason and all others were delivered (US-005).
3. **Given** a restart, a rate limit or a lost session during the order, **when** the cause is over, **then** the order ends with the same files as without the interruption (US-006).
4. **Given** a cancelled order, **when** the service has confirmed it, **then** the target folder holds finished files only (US-006).
5. **Given** any order, **when** it has ended, **then** nothing outside its target folder and the state volume has changed (US-007).

## Derived requirements

Change `tidal-source-service`:

- `downloads` – Target folder
- `downloads` – Quality of a download
- `downloads` – No decryption
- `downloads` – Complete files only
- `downloads` – File names
- `downloads` – Tags and cover
- `downloads` – Failed tracks
- `downloads` – Waiting tasks
- `downloads` – Restart
- `downloads` – Cancel
- `downloads` – Parallel downloads
- `service` – Rate limits
