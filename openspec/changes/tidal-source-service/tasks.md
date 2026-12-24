# Tasks

Each group is one sprint of `docs/sprint-plan.md` and one pull request. A test names the scenarios it proves (design decision 9).

## 1. Walking skeleton

- [x] 1.1 `pyproject.toml` with uv, ruff, pytest and the pinned streamrip; packages as in `AGENTS.md`; verify that the documented commands run
- [x] 1.2 Configuration from the environment; verify with the scenarios of `service` – Configuration
- [x] 1.3 Models of the contract and the error form, including validation errors; verify with the scenarios of `service` – Interface v1
- [x] 1.4 Adapter interface with its own types and errors, and a fake adapter for tests and development
- [x] 1.5 All routes on the fake adapter; verify with contract tests for every endpoint and error code
- [x] 1.6 `GET /v1/health` with volume problems; verify with the scenario Imports volume not writable
- [x] 1.7 `Containerfile` and CI (tests, linters, `openspec validate --all --strict`, image build); verify with the scenario Rootless container
- [x] 1.8 Remove server-sent events from `README.md` and `AGENTS.md` (#3)

## 2. Tidal session

- [x] 2.1 Session file in the state volume; verify permissions, interrupted write and damaged file
- [x] 2.2 Device login that asks Tidal by itself; verify with the scenarios of `session` – Device login at Tidal (#1)
- [x] 2.3 Renewal and lost sessions, telling definite from temporary failures; verify with the scenarios of both requirements (Access token refused early: with the search, 3.2)
- [x] 2.4 Logout, also during a renewal; verify with its scenarios
- [x] 2.5 Protection of secrets in logs and answers; verify with the scenarios of `service` – No secrets outside the state volume (#7; Debug logging: with the downloads, 5.2)
- [ ] 2.6 By hand with a real account: log in, restart, log out; request the stream information of a few tracks in both qualities without downloading and note only the format and whether it is encrypted (#4); with `tools/check_tidal.py` (#15; before sprint 4)

## 3. Catalogue

- [x] 3.1 Request budget (also for the requests of the session), rate limits and provider problems in the health; verify with the scenarios of `service` – Rate limits and Health
- [x] 3.2 Search with pages and single hits (#6); verify with the scenarios of `catalogue` – Search and with Access token refused early
- [x] 3.3 Links and resolving, including long playlists, videos and unavailable tracks; verify with their scenarios
- [x] 3.4 Offered quality and the time limit; verify with their scenarios (#9)

## 4. Download tasks

- [ ] 4.1 Target check and file names; verify with the scenarios of `downloads` – Target folder and File names
- [ ] 4.2 Task store and runner on the fake adapter, with attempts, failures and the shared limit; verify with the scenarios of `downloads` – Failed tracks and Parallel downloads
- [ ] 4.3 Waiting for rate limits and logins; verify with the scenarios of `downloads` – Waiting tasks
- [ ] 4.4 Restart and cancel; verify with their scenarios, killing the real process for the restart

## 5. Tidal downloads

- [ ] 5.1 Stream selection with fallback and refusal of encrypted streams (#4); verify with the scenarios of `downloads` – Quality of a download and No decryption
- [ ] 5.2 Download with status and size check that does not block the service (#8); verify with a local test server that breaks off, stalls and answers with errors, and with the scenarios Health during downloads and Debug logging
- [ ] 5.3 Tags and cover on generated FLAC and M4A files; verify with their scenarios

## 6. Acceptance and release

- [ ] 6.1 README: installation, settings, limits, and what a logout does not do; deployment files without the placeholder notes
- [ ] 6.2 Publish the image for amd64 and arm64 from a version tag; verify by pulling and starting it
- [ ] 6.3 By hand with a real account and the real core: the acceptance criteria of UC-001 to UC-004; note the result in the pull request without personal data
- [ ] 6.4 Every scenario has a test that names it, or is part of 6.3 with a reason; then archive this change
