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

6. **Protected track**
   - **Given** Tidal delivers a track only encrypted,
   - **when** I order it,
   - **then** it fails with this reason, and nothing of it is downloaded.
7. **Smaller files**
   - **Given** a track is available as FLAC,
   - **when** I order it as AAC 320,
   - **then** I get AAC 320.
8. **Cover**
   - **Given** the album has a front cover,
   - **when** the order is done,
   - **then** the files contain it.
9. **Disk full**
   - **Given** the volume is full,
   - **when** a track is downloaded,
   - **then** it fails with this reason, and no unfinished file remains.

## Requirements

Change `tidal-source-service`:

- `downloads` – Complete files only (criteria 1, 2)
- `downloads` – Tags and cover (criteria 1, 8)
- `downloads` – Quality of a download (criteria 3, 7)
- `downloads` – Failed tracks (criteria 4, 9)
- `downloads` – No decryption (criterion 6)
- `downloads` – File names (criterion 5)
