# AGENTS.md – anthology-source-streamrip

Instructions for AI coding agents (Claude Code, opencode and others) working in this repository.
`CLAUDE.md` only imports this file; keep all rules here.

## Project

`anthology-source-streamrip` is an optional **source service** for Anthology. It wraps [streamrip](https://github.com/nathom/streamrip) and exposes it through the Anthology **source service interface v1**. The Anthology core lives in a separate repository and talks to this service only over HTTP inside the Anthology pod.

- Contract (source of truth): [`docs/architecture/source-service-api.md`](https://github.com/anthology-music/anthology/blob/main/docs/architecture/source-service-api.md) in the core repository.
- Decision and rationale: [ADR 0017](https://github.com/anthology-music/anthology/blob/main/docs/adr/0017-source-services-outside-core.md).
- This service never decides about duplicates, quality or the library – the core does. It searches, resolves and downloads.

## Language

- Conversation: reply in the language the user writes in.
- Everything in the repository is English: code, identifiers, comments, commit messages and documentation.

## Rules (do not break)

- **Implement the contract exactly.** Endpoints, fields and semantics follow the core's `source-service-api.md`. Breaking changes need a new version prefix agreed in the core repository first.
- **Write only into the `imports` volume** (`/data/imports`), never into the library or any other path.
- **Credentials** are passed by the core per request or at login. Never log them, never return them, never persist them outside the service's own state volume.
- **Respect the upstream service:** rate limits, back-off on errors, no circumvention of DRM or access controls. Report rate limits so that the core can make items wait instead of failing.
- **Use streamrip as a library** where it offers an API; do not parse its command-line output unless there is no alternative.
- **Report progress** per item; downloads must be resumable or restartable after a container restart.
- **Health:** `GET /v1/health` reports version, upstream reachability and login state.

## Spec-driven workflow (OpenSpec)

As in the core repository. The source of truth for behavior is `openspec/specs/<domain>/spec.md`; the domains are `service`, `session`, `catalogue` and `downloads`. Use cases and user stories are in `docs/requirements/`.

1. Before implementing anything that changes behavior, read the contract and the affected specs.
2. New or changed behavior needs an OpenSpec change in `openspec/changes/<change-name>/` (proposal, design if needed, tasks, delta specs). Use the `opsx` commands (`/opsx:propose`, `/opsx:update`, `/opsx:apply`, `/opsx:archive`; in opencode `/opsx-propose` etc.).
3. Implement only what the change's tasks describe; tick tasks off as you go.
4. Archive the change when done so that the specs reflect the new state.
5. Work in the order of `docs/sprint-plan.md`; its definition of done applies to every pull request.
6. Specs never repeat the contract; they define what it leaves open.

Requirements use **SHALL/MUST**; every requirement has at least one `#### Scenario:` with **WHEN/THEN**. A test names the scenarios it proves: `@pytest.mark.scenario("<spec> > <requirement> > <scenario>")`.

## Structure

```
anthology_source_streamrip/
  api/         FastAPI routes of the v1 interface (info, search, resolve, download, tasks, health)
  adapter/     thin wrapper around streamrip (search, resolve, download)
  tasks/       download tasks, progress, restart recovery
  core/        configuration, paths, logging, version
docs/requirements/  use cases and user stories
openspec/      specs (truth) and changes
tests/
  unit/        tests of adapter mapping and task handling with streamrip mocked
  contract/    tests against the v1 contract schema of the core
tools/         checks by hand, never part of the image
deploy/
  quadlet/     Quadlet file for the Anthology pod
  compose.snippet.yaml
```

## Stack

- Python 3.12+, managed with **uv**; **FastAPI**, **pydantic** v2, **httpx**.
- Tests: **pytest** + **pytest-asyncio**; lint/format: **ruff**.
- Container: OCI image built from a `Containerfile`, published as `ghcr.io/anthology-sources/anthology-source-streamrip`.

## Commands

```
uv sync && uv run pytest && uv run ruff check . && uv run ruff format --check .
openspec validate --all --strict
podman build -t anthology-source-streamrip -f Containerfile .
```

Run the tests and linters before finishing a task.

`uv run python -m anthology_source_streamrip --fake` serves test data for trying the service with a real core; outside the container set `ANTHOLOGY_SOURCE_IMPORTS_DIR` and `ANTHOLOGY_SOURCE_STATE_DIR` to existing folders. `tools/check_tidal.py` checks the login and the streams by hand with a real account. `deploy/smoke-test.sh <image>` starts and checks a built image.

## Tests

- Never download real content in tests or CI. streamrip is mocked; media fixtures are generated (sine tones, silence).
- Contract tests validate every response against the schema published by the core.

## Git

- Conventional Commits (`feat(api): …`, `fix(adapter): …`).
- **Agents always use the bot account for GitHub**, that is the login of the `gh` CLI (`GH_TOKEN`), for pushes as well as for issues and pull requests. The SSH remote uses a read-only deploy key, so push over HTTPS:
  `git -c credential.helper= -c credential.helper='!gh auth git-credential' push https://github.com/anthology-sources/anthology-source-streamrip.git HEAD`
- Agents never push to `main`; changes go through a branch and a pull request.

## Project state and findings

- **The repository is the only place for project state.** Never use an agent's own memory (for example Claude Code's memory directory) for this project, neither to save nor to look up its state.
- **Record findings as GitHub issues** in this repository: open questions, gaps in the contract, bugs and upstream problems. Search the existing issues first; write what was found, where, and what is needed.
- `README.md` › Status holds the current state in short and links the issues. Update it when the state changes.
- Never put credentials, tokens or personal data in an issue; issues are public.

## License

This repository is **GPL-3.0-only**. It must stay GPL-3.0-only because it uses streamrip. It is never imported by the MIT core.

## Never

- Commit credentials, tokens, cookies or `.env` files.
- Add copyrighted audio, video or cover art to the repository.
- Write outside `/data/imports`.
