# US-003: Search Tidal

**Use case:** [UC-002 Find music on Tidal](../use-cases/UC-002-find-music.md)

> **As** an Anthology user who may order music,
> **I want** to search Tidal for albums, tracks and playlists,
> **so that** I find what my library is missing.

## Acceptance criteria

1. **Results**
   - **Given** Tidal is connected,
   - **when** I search for an album,
   - **then** I see matching albums with artist, year, number of tracks and quality.
2. **Single hit**
   - **Given** exactly one item matches,
   - **when** I search for it,
   - **then** I see it.
3. **More results**
   - **Given** there are more results than fit on a page,
   - **when** I scroll on,
   - **then** further results follow without repeating earlier ones, up to the service's limit.
4. **Real quality**
   - **Given** a track is marked as hi-res at Tidal but the service can only get CD quality,
   - **when** I see it in the results,
   - **then** CD quality is shown.
5. **Too many requests**
   - **Given** Tidal limits the requests,
   - **when** I search,
   - **then** I learn that the source is limited, instead of seeing an empty result.

6. **Tidal slow**
   - **Given** Tidal does not answer,
   - **when** I search,
   - **then** I learn within ten seconds that the source did not answer.
7. **Nothing found**
   - **Given** Tidal has no hit,
   - **when** I search,
   - **then** I see an empty result and no error.

## Requirements

Change `tidal-source-service`:

- `catalogue` – Search (criteria 1–3, 7)
- `catalogue` – Honest offered quality (criterion 4)
- `service` – Rate limits (criterion 5)
- `catalogue` – Answers in time (criterion 6)
