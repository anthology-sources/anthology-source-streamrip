# anthology-source-streamrip

Optional source service for [Anthology](https://github.com/anthology-music/anthology), based on [streamrip](https://github.com/nathom/streamrip).

- **Provides:** Tidal (initially); streamrip also supports Qobuz, Deezer and SoundCloud.
- **License: GPL-3.0-only** (see `LICENSE`). streamrip is licensed under GPL-3.0-only. The Anthology core (MIT) does not import this code; it calls the service through the versioned source service interface and reads finished files from the shared `imports` volume.
- Runs as its own, **optional** container (`anthology-source-streamrip`) in the Anthology pod. Without it, Anthology works normally and the sources it provides are hidden.
- Users are responsible for using it in line with the terms of service of the services it accesses.

## Interface

Implements the source service interface v1 defined by the core: [`docs/architecture/source-service-api.md`](https://github.com/anthology-music/anthology/blob/main/docs/architecture/source-service-api.md) (decision: [ADR 0017](https://github.com/anthology-music/anthology/blob/main/docs/adr/0017-source-services-outside-core.md)).

| Endpoint | Purpose |
|---|---|
| `GET /v1/info` | service id, display name, interface version, capabilities (video: no) |
| `POST`, `GET`, `DELETE /v1/login/device` | device login at Tidal: start, state, cancel |
| `POST /v1/logout` | end the session and delete it |
| `POST /v1/search` | search albums, tracks, playlists |
| `POST /v1/resolve` | resolve a link into items with ISRC, duration and offered quality |
| `POST /v1/download` | download items into the shared `imports` volume; returns a task ID |
| `GET /v1/tasks/{id}` | progress and result |
| `DELETE /v1/tasks/{id}` | cancel a task |
| `GET /v1/health` | health, version, login state |

## Running

Add the container to the Anthology pod and register it with the core:

```
# Podman with Quadlet
cp deploy/quadlet/* ~/.config/containers/systemd/
systemctl --user daemon-reload && systemctl --user restart anthology-pod

# Anthology core configuration (containers in a Quadlet pod share localhost)
ANTHOLOGY_SOURCE_SERVICES=http://localhost:8420,...
```

Docker/Compose users merge `deploy/compose.snippet.yaml` into Anthology's `compose.yaml` and use `http://anthology-source-streamrip:8420` in `ANTHOLOGY_SOURCE_SERVICES`.

The service listens on port 8420 (`ANTHOLOGY_SOURCE_PORT`); ports 8420–8429 are reserved for source services.

## Settings

All settings are optional environment variables.

| Variable | Default | Allowed |
|---|---|---|
| `ANTHOLOGY_SOURCE_PORT` | 8420 | 1 to 65535 |
| `ANTHOLOGY_SOURCE_REQUESTS_PER_MINUTE` | 60 | 1 to 60 |
| `ANTHOLOGY_SOURCE_PARALLEL_DOWNLOADS` | 1 | 1 to 4 |
| `ANTHOLOGY_SOURCE_LOG_LEVEL` | `info` | `debug`, `info`, `warning`, `error` |

## Account

An admin connects Tidal in Anthology's source settings by confirming a link. The session is stored in the service's state volume, in a file that only the service can read, and renewed automatically.

A logout deletes this session. It does not withdraw the access at Tidal, because streamrip offers no function for that; you can do so in your Tidal account.

## Status

The foundation is built: the container runs, the core finds the service, and every endpoint answers. A Tidal account can be connected and disconnected, and Tidal can be searched. Downloading follows. Nothing of this has been checked with a real account yet ([#15](https://github.com/anthology-sources/anthology-source-streamrip/issues/15)). No image is published yet. The v1 contract in the core repository covers everything needed to start, including the device login. What this service has to do is described in the [use cases and user stories](docs/requirements/README.md) and in the OpenSpec change [`tidal-source-service`](openspec/changes/tidal-source-service/proposal.md), whose tasks show the progress. The [sprint plan](docs/sprint-plan.md) gives the order.

Open points:

- [#2](https://github.com/anthology-sources/anthology-source-streamrip/issues/2) – no machine-readable v1 schema for the contract tests
- [#4](https://github.com/anthology-sources/anthology-source-streamrip/issues/4) – refuse encrypted Tidal streams instead of decrypting them
- [#8](https://github.com/anthology-sources/anthology-source-streamrip/issues/8) – streamrip's downloads are unchecked and block the event loop
- [#9](https://github.com/anthology-sources/anthology-source-streamrip/issues/9) – no lossless hi-res from Tidal with streamrip 2.1.0
