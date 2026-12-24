# Spec Delta

## ADDED Requirements

### Requirement: Target folder
The service SHALL write downloads only below the requested target and SHALL refuse a target that is not below the imports volume after resolving relative parts and symbolic links.

#### Scenario: Target outside
- **WHEN** a download with the target `/data/imports/../library` is requested
- **THEN** the answer is `invalid_request`, and no folder and no task are created

#### Scenario: Symbolic link
- **WHEN** the target leads through a symbolic link out of the imports volume
- **THEN** the answer is `invalid_request`

### Requirement: Quality of a download
A track SHALL be downloaded in the requested quality or, if the service cannot get it, in the next lower one that is available; `best` means the highest the service can get. The service MUST NOT deliver a higher quality than requested or convert audio.

#### Scenario: Best quality
- **WHEN** `best` is requested for a track that is available as FLAC and as AAC
- **THEN** the track is delivered as FLAC with 16 bit and 44,100 Hz

#### Scenario: Requested quality missing
- **WHEN** `flac_cd` is requested for a track that exists only as AAC
- **THEN** the track is delivered as AAC, unchanged

#### Scenario: Hi-res requested
- **WHEN** `flac_hires` is requested
- **THEN** the track is delivered as `flac_cd`

#### Scenario: Lossy requested
- **WHEN** `aac_320` is requested for a track that is available as FLAC
- **THEN** the track is delivered as AAC with 320 kbit/s

### Requirement: No decryption
The service MUST NOT download or decrypt a stream that Tidal marks as encrypted.

#### Scenario: Encrypted stream
- **WHEN** Tidal answers with an encrypted stream for a track
- **THEN** its item is `failed` with a message that says so
- **AND** no audio data is requested, and the other tracks continue

### Requirement: Complete files only
A file SHALL get its final name only after its size matches what Tidal announced and its tags are written; until then it SHALL be named as the contract prescribes for unfinished files. The item SHALL report its progress while it downloads.

#### Scenario: Connection breaks
- **WHEN** a connection ends before the announced size is reached
- **THEN** no file with the final name exists

#### Scenario: Connection stalls
- **WHEN** no data arrives for 30 seconds during a track
- **THEN** the attempt ends as a temporary failure

#### Scenario: Error page instead of audio
- **WHEN** the download address answers with an HTTP error
- **THEN** the answer is not saved as a track

#### Scenario: Progress
- **WHEN** half of a track is downloaded
- **THEN** its item reports a progress of about 0.5

### Requirement: File names
Files SHALL be named `<track number> <title>.<extension>`, with the number in at least two digits, and `<disc>-<track number> <title>.<extension>` for albums with several discs, directly in the target folder. Characters that common file systems forbid SHALL be replaced, names SHALL be at most 200 bytes long, and an existing file MUST NOT be overwritten by a different track.

#### Scenario: Album track
- **WHEN** track 1 "Eisfeld" of an album with one disc is downloaded as FLAC
- **THEN** its file is `01 Eisfeld.flac`

#### Scenario: Several discs
- **WHEN** track 3 of disc 2 is downloaded
- **THEN** its file name starts with `2-03`

#### Scenario: Same name twice
- **WHEN** a playlist contains two different tracks that would get the same name
- **THEN** both files exist, the second with a number added

#### Scenario: Special characters
- **WHEN** a title is `AC/DC: ../Live?`
- **THEN** the file lies directly in the target folder and its name contains none of `/ : ?`

#### Scenario: Very long title
- **WHEN** a title has 300 characters
- **THEN** the file name has at most 200 bytes, is valid UTF-8 and keeps its extension

### Requirement: Tags and cover
Every file SHALL carry title, artist, album, album artist, track and disc number, release date and ISRC as far as Tidal knows them, and the album's front cover if there is one. A missing cover MUST NOT let the track fail.

#### Scenario: Tags written
- **WHEN** a track with an ISRC is downloaded
- **THEN** its file contains the title, artist, album, track number and ISRC that resolving returned

#### Scenario: Cover embedded
- **WHEN** the album of a track has a front cover
- **THEN** the file contains it

#### Scenario: Cover not available
- **WHEN** the cover cannot be downloaded
- **THEN** the track is `done` without a cover

### Requirement: Failed tracks
A track SHALL be tried at most three times, with growing pauses, when it fails for a temporary reason, and SHALL fail at once for a permanent one. A failed track SHALL carry a message in plain words and MUST NOT stop the other tracks of its task. A task SHALL be `failed` only if none of its tracks is done, else `done`.

#### Scenario: Short interruption
- **WHEN** the connection breaks once during a track
- **THEN** the track is downloaded again and ends as `done`

#### Scenario: Persistent interruption
- **WHEN** a track fails three times for a temporary reason
- **THEN** its item is `failed` with that reason and is not tried again

#### Scenario: Not available in the region
- **WHEN** Tidal refuses a track for the account's region
- **THEN** its item is `failed` with that reason after one attempt
- **AND** the other tracks are downloaded

#### Scenario: Disk full
- **WHEN** a file cannot be written because the volume is full
- **THEN** its item is `failed` with that reason and the unfinished file is deleted

#### Scenario: Nothing downloaded
- **WHEN** all tracks of a task have failed
- **THEN** the task is `failed`

#### Scenario: Partly failed task
- **WHEN** nine of ten tracks are done and one has failed
- **THEN** the task is `done`

### Requirement: Waiting tasks
While a rate limit is active or the service is logged out, tasks SHALL wait with the reason and SHALL continue by themselves afterwards. Waiting MUST NOT count as a failed attempt.

#### Scenario: Rate limit during a task
- **WHEN** Tidal reports a rate limit during a task
- **THEN** the task is `waiting` with `rate_limited` and the time it lasts until
- **AND** it continues afterwards, and no track has failed

#### Scenario: Logout during a track
- **WHEN** the service is logged out while a track is being downloaded
- **THEN** the download stops and the task is `waiting` with `login_required`

#### Scenario: Login after waiting
- **WHEN** a login is confirmed while a task waits with `login_required`
- **THEN** the task continues with the unfinished tracks

#### Scenario: Request while logged out
- **WHEN** a download is requested while the service is logged out
- **THEN** the answer is `401` with `login_required` and no task is created

### Requirement: Restart
Tasks SHALL be stored in the state volume and SHALL continue after a restart under the same ID. Finished tracks SHALL be kept; an interrupted track SHALL start from its beginning. An ended task SHALL stay readable for 24 hours.

#### Scenario: Restart during a track
- **WHEN** the service restarts while the fifth of ten tracks is being downloaded
- **THEN** the task continues with the fifth track, whose old unfinished file is gone
- **AND** the first four are still `done` and are not downloaded again

#### Scenario: Restart after the end
- **WHEN** the service restarts one hour after a task ended
- **THEN** the task can still be read with its files

#### Scenario: Finished file gone
- **WHEN** the core has already moved the finished files of a running task
- **THEN** they are not downloaded again after a restart

### Requirement: Cancel
Cancelling a task SHALL stop it, delete its unfinished file and keep its finished ones. The answer SHALL come only when nothing is written for the task any more.

#### Scenario: Cancelled during a track
- **WHEN** a task with seven finished tracks and one being downloaded is cancelled
- **THEN** after the answer the target folder contains exactly the seven finished files
- **AND** the task is readable, with seven items `done` and the others `failed`

#### Scenario: Cancelled while waiting
- **WHEN** a task that waits for a login is cancelled
- **THEN** it does not continue after the next login

#### Scenario: Unknown task
- **WHEN** a task is cancelled that does not exist
- **THEN** the answer is `404` with `not_found`

### Requirement: Parallel downloads
The service SHALL download one track at a time by default. The number SHALL be configurable from 1 to 4 and SHALL apply to all tasks together.

#### Scenario: Two orders
- **WHEN** two tasks run with the default setting
- **THEN** at no time are two tracks downloaded at once
- **AND** both tasks make progress in turn

#### Scenario: Higher setting
- **WHEN** three tracks at the same time are configured and a task has ten
- **THEN** up to three tracks are downloaded at once, and never more
