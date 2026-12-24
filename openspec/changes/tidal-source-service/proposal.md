# Proposal

## Why

Anthology offers streaming sources only through optional source services (core ADR 0017). This repository holds the first one, but so far only its scaffold. The core supports everything that Tidal needs since the device login was added to the interface v1, so the service can be built.

## What Changes

- The service implements the core's source service interface v1 for Tidal, based on streamrip.
- Admins connect Tidal by confirming a link and can disconnect it again (UC-001).
- Users search Tidal and paste links (UC-002).
- The core lets the service download tracks into the shared imports volume. Downloads survive restarts, rate limits and lost sessions, and can be cancelled (UC-003).
- Admins install the service as a container with safe defaults and see its state (UC-004).

Not part of this change: Qobuz, Deezer and SoundCloud, videos, lossless hi-res (#9), lyrics, and more than one account.

## Capabilities

### New Capabilities

- `service`: the interface, configuration, container, health, rate limits and the protection of secrets.
- `session`: device login, renewal, lost sessions and logout.
- `catalogue`: search, links, tracks and offered quality.
- `downloads`: tasks, files, quality, failures, waiting, restart and cancelling.

### Modified Capabilities

None.

## Impact

- **Domains:** `service`, `session`, `catalogue`, `downloads`.
- **Contract:** no change needed. Its example for `GET /v1/info` lists `flac_hires`, which this service does not offer (#9); a machine-readable schema would help the contract tests (#2).
- **Dependencies:** streamrip (GPL-3.0-only), FastAPI, pydantic, httpx, uvicorn.
- **Deployment:** the existing Quadlet and Compose files; the image has to be built first.
