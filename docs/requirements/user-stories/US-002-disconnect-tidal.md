# US-002: Disconnect Tidal

**Use case:** [UC-001 Connect and disconnect a Tidal account](../use-cases/UC-001-connect-tidal-account.md)

> **As** an admin of an Anthology installation,
> **I want** to disconnect Tidal,
> **so that** the installation can no longer use my account.

## Acceptance criteria

1. **Session deleted**
   - **Given** Tidal is connected,
   - **when** I log out,
   - **then** the service has deleted the stored session and is still logged out after a restart.
2. **Tidal unreachable**
   - **Given** Tidal cannot be reached,
   - **when** I log out,
   - **then** the logout succeeds all the same.
3. **Pending login**
   - **Given** a login is pending,
   - **when** I log out and the link is confirmed afterwards,
   - **then** the service stays logged out.
4. **Running downloads**
   - **Given** an order is downloading,
   - **when** I log out,
   - **then** no further data is downloaded, and the order waits for the next login.

## Requirements

Change `tidal-source-service`:

- `session` – Logout (criteria 1–3)
- `downloads` – Waiting tasks (criterion 4)
