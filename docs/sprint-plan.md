# Sprint plan

The order in which the change [`tidal-source-service`](../openspec/changes/tidal-source-service/proposal.md) is built. What has to be done is in its [tasks](../openspec/changes/tidal-source-service/tasks.md), one group per sprint; ticked tasks show the progress. This page holds the goals, the order and the reasons, and changes only when the plan changes.

A sprint is defined by its goal, not by a number of days: it ends when its pull request is merged. The next one starts after that.

| Sprint | Goal | Stories accepted | Issues | State |
|---|---|---|---|---|
| 1 – Walking skeleton | The core finds the service in a container; every endpoint answers with test data | – (parts of US-007) | #3 | done |
| 2 – Tidal session | An admin connects and disconnects a real Tidal account | US-001 | #1, #7 | merged, check by hand open (#15) |
| 3 – Catalogue | Users search Tidal and open links | US-003, US-004 | #6, #9 | in review |
| 4 – Download tasks | Orders with test data survive restarts, waiting and cancelling | US-002 | – | planned |
| 5 – Tidal downloads | A real album arrives complete and tagged | US-005, US-006, US-008 | #4, #8 | planned |
| 6 – Acceptance and release | Anyone can install the published image | US-007, UC-001 to UC-004 | – | planned |

A story is accepted in the first sprint in which all its criteria can be met. US-002 therefore waits for sprint 4 (its last criterion needs download tasks), and US-006 and US-008 for sprint 5 (real downloads).

## Why this order

- **Session before everything else from Tidal:** nothing works without it, and the greatest uncertainty is whether streamrip 2.1.0 still gets a session and unencrypted streams from Tidal.
- **Download tasks before Tidal downloads:** restart, waiting and cancelling can be tested completely without Tidal, and errors there are the ones that damage orders.
- **Container in the first sprint:** each later sprint can be tried with the real core.

Sprints 3 and 4 do not depend on each other and may change places.

## Decision after sprint 2

Task 2.6 checks with a real account whether Tidal gives the service unencrypted streams. The maintainer has postponed it (#15). Sprint 3 does not depend on it, so it is built before; the downloads do, so the check has to be done before sprint 4.

- **Yes:** the plan continues.
- **Only in AAC:** the service offers `aac_320` only; the specs are changed first.
- **No:** the plan stops before sprint 4. The rule against decryption stays, so another way to Tidal would be needed.

## Definition of ready

- The tasks of the sprint name the scenarios that prove them.
- No open issue leaves the behavior of the sprint undecided.
- The previous sprint is merged.

## Definition of done

- All tasks of the group are ticked, and each of their scenarios has a test that names it.
- The criteria of the stories accepted in this sprint are checked and noted in the pull request.
- Tests, linters and `openspec validate --all --strict` pass locally and in CI.
- Findings are recorded as issues, solved issues are closed, and the status in the README and the table above are up to date.
- The maintainer has merged the pull request into `main`.

## Needed from the maintainer

| When | What |
|---|---|
| Each sprint | review and merge |
| Before sprint 4 | a Tidal account (#15): confirm the login link and withdraw the access once |
| Sprint 5 and 6 | an Anthology installation for the acceptance by hand |
| Sprint 6 | permission to publish packages for `ghcr.io/anthology-sources` |

## Risks

| Risk | Sprint | Answer |
|---|---|---|
| Tidal refuses streamrip's client or gives encrypted streams only | 2 | decision after sprint 2 |
| Tidal limits or blocks the account | 2, 3, 5 | careful defaults; only few requests by hand |
| streamrip's old dependencies conflict with ours | 1 | first task of sprint 1; pinned versions |
| The contract changes meanwhile | all | read it again at the start of each sprint |
