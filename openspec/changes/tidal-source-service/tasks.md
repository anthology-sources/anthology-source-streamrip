# Tasks

Each group is one pull request. A test names the scenarios it proves (design decision 8).

## 1. Foundation

- [ ] 1.1 `pyproject.toml` with uv, ruff, pytest and the pinned streamrip; packages as in `AGENTS.md`; verify that the documented commands run
- [ ] 1.2 Configuration from the environment with the limits of design decision 5; verify that values outside the allowed range stop the start with a clear message
- [ ] 1.3 Models of the contract and the error form, including validation errors; verify with the scenarios of `service` – Interface v1
- [ ] 1.4 Adapter interface with its own types and errors, and a fake adapter for tests
- [ ] 1.5 All routes on the fake adapter, including `GET /v1/health`; verify with contract tests for every endpoint and error code
- [ ] 1.6 Task store and runner with fake downloads: waiting, attempts, restart, cancel and the shared limit; verify with the scenarios of `downloads` that do not need Tidal
- [ ] 1.7 Target check and file names; verify with the scenarios of `downloads` – Target folder and File names
- [ ] 1.8 `Containerfile` and CI (tests, linters, `openspec validate --all --strict`, image build); verify that the container answers `GET /v1/health` as a non-root user
- [ ] 1.9 Remove server-sent events from `README.md` and `AGENTS.md` (#3)

## 2. Session

- [ ] 2.1 Session file in the state volume; verify permissions, interrupted write and damaged file
- [ ] 2.2 Device login that asks Tidal by itself; verify with the scenarios of `session` – Device login at Tidal (#1)
- [ ] 2.3 Renewal and lost sessions, telling definite from temporary failures; verify with the scenarios of both requirements
- [ ] 2.4 Logout, also during a renewal and with waiting tasks; verify with its scenarios
- [ ] 2.5 Protection of secrets in logs and answers; verify with the scenarios of `service` – No secrets outside the state volume (#7)

## 3. Catalogue and downloads

- [ ] 3.1 Search with pages and single hits (#6), and rate limits; verify with the scenarios of `catalogue` – Search and `service` – Rate limits
- [ ] 3.2 Links and resolving, including long playlists, videos and unavailable tracks; verify with their scenarios
- [ ] 3.3 Offered quality and the time limit; verify with their scenarios (#9)
- [ ] 3.4 Stream selection with fallback and refusal of encrypted streams (#4); verify with the scenarios of `downloads` – Quality of a download and No decryption
- [ ] 3.5 Download with status and size check that does not block the service (#8); verify with a local test server that breaks off, stalls and answers with errors
- [ ] 3.6 Tags and cover on generated FLAC and M4A files; verify with their scenarios
- [ ] 3.7 README: installation, settings, limits, and what a logout does not do

## 4. Acceptance

- [ ] 4.1 By hand, with a real account and the real core: log in, restart, search, paste a link, order an album, cancel an order, log out; note the result in the pull request without personal data
- [ ] 4.2 Every scenario has a test that names it or is part of 4.1; then archive this change
