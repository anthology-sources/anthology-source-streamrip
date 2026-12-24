# US-004: Paste a Tidal link

**Use case:** [UC-002 Find music on Tidal](../use-cases/UC-002-find-music.md)

> **As** an Anthology user who may order music,
> **I want** to paste a link that I copied or was sent from Tidal,
> **so that** I get to its tracks without searching.

## Acceptance criteria

1. **Usual links**
   - **Given** a link to an album, a track or a playlist, from the Tidal website, the web player or the share menu,
   - **when** I paste it,
   - **then** I see the item with all its tracks in order.
2. **Long playlist**
   - **Given** a playlist with 250 tracks,
   - **when** I paste its link,
   - **then** I see all 250 tracks.
3. **Videos in a playlist**
   - **Given** a playlist that also contains videos,
   - **when** I paste its link,
   - **then** I see its tracks only.
4. **Unavailable tracks**
   - **Given** an album with a track that is not available for the account,
   - **when** I paste its link,
   - **then** the track is listed without a quality.
5. **Other links**
   - **Given** a link to an artist or to another website,
   - **when** I paste it,
   - **then** I learn that the link is not supported.

6. **Item gone**
   - **Given** a link to an album that Tidal no longer has,
   - **when** I paste it,
   - **then** I learn that it was not found.

## Requirements

Change `tidal-source-service`:

- `catalogue` – Links (criteria 1, 5, 6)
- `catalogue` – Resolved tracks (criteria 1–4)
