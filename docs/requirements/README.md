# Use cases and user stories

This folder describes **why** and **for whom** this source service does something. It follows the format of the [core repository](https://github.com/anthology-music/anthology/tree/main/docs/requirements); the numbers are its own.

- `use-cases/UC-<nnn>-<name>.md` – a goal of an actor with its flows; each use case lists the requirements derived from it.
- `user-stories/US-<nnn>-<name>.md` – a piece of user-visible work with acceptance criteria, linked to its use case and requirements.

The binding behavior is defined in `openspec/specs/` (or, while a change is open, in its delta specs under `openspec/changes/<change>/specs/`), and the interface in the core's [contract](https://github.com/anthology-music/anthology/blob/main/docs/architecture/source-service-api.md). Use cases and stories link to the requirements by spec and requirement name; they never redefine them. When a requirement changes, update the links here.

Users never talk to this service directly: they use the Anthology app, and the core calls the service. What the app shows is specified in the core.

| ID | Title | Change |
|---|---|---|
| UC-001 | [Connect and disconnect a Tidal account](use-cases/UC-001-connect-tidal-account.md) | `tidal-source-service` |
| UC-002 | [Find music on Tidal](use-cases/UC-002-find-music.md) | `tidal-source-service` |
| UC-003 | [Download tracks into the imports volume](use-cases/UC-003-download-tracks.md) | `tidal-source-service` |
| UC-004 | [Install and operate the service](use-cases/UC-004-operate-service.md) | `tidal-source-service` |
| US-001 | [Connect Tidal by confirming a link](user-stories/US-001-connect-tidal.md) | `tidal-source-service` |
| US-002 | [Disconnect Tidal](user-stories/US-002-disconnect-tidal.md) | `tidal-source-service` |
| US-003 | [Search Tidal](user-stories/US-003-search-tidal.md) | `tidal-source-service` |
| US-004 | [Paste a Tidal link](user-stories/US-004-paste-tidal-link.md) | `tidal-source-service` |
| US-005 | [Order an album](user-stories/US-005-order-album.md) | `tidal-source-service` |
| US-006 | [Orders survive interruptions](user-stories/US-006-orders-survive-interruptions.md) | `tidal-source-service` |
| US-007 | [Install the service](user-stories/US-007-install-service.md) | `tidal-source-service` |
| US-008 | [See why Tidal is not available](user-stories/US-008-see-service-state.md) | `tidal-source-service` |

## Acceptance criteria

Each level has its own, and each is accepted differently:

| Level | Form | Accepted by |
|---|---|---|
| Requirement | scenarios (WHEN/THEN) in the spec | an automated test that names the scenario |
| User story | numbered criteria (Given/when/then), each linked to requirements | the tests of these requirements, checked at the end of the sprint |
| Use case | numbered criteria for the whole flow | by hand with the real core and a real account, at the latest in the last sprint |

The section in the use cases is an addition to the core's format.
