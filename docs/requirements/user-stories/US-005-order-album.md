# US-005: Order an album

**Use case:** [UC-003 Download tracks into the imports volume](../use-cases/UC-003-download-tracks.md)

> **As** an Anthology user who may order music,
> **I want** the tracks I ordered to arrive complete, tagged and in the best quality I asked for,
> **so that** they enter the library without manual work.

## Acceptance criteria

1. **Complete album**
   - **Given** I order an album of ten tracks in CD quality,
   - **when** the order is done,
   - **then** ten complete FLAC files with title, artist, album, track number and ISRC were delivered.
2. **Progress**
   - **Given** an order is running,
   - **when** I look at it,
   - **then** I see the progress of the track that is being downloaded.
3. **Lower quality only**
   - **Given** one track exists in AAC only,
   - **when** I order it in CD quality,
   - **then** it is delivered as AAC and not converted.
4. **One track fails**
   - **Given** one track is not available for the account,
   - **when** I order the album,
   - **then** this track fails with a reason, and the other nine arrive.
5. **Same titles**
   - **Given** a playlist with two different tracks of the same title and number,
   - **when** I order it,
   - **then** both arrive.

## Requirements

Change `tidal-source-service`:

- `downloads` – Complete files only (criteria 1, 2)
- `downloads` – Tags and cover (criterion 1)
- `downloads` – Quality of a download (criterion 3)
- `downloads` – Failed tracks (criterion 4)
- `downloads` – No decryption (criterion 4)
- `downloads` – File names (criterion 5)
