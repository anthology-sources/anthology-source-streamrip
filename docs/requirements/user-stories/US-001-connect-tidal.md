# US-001: Connect Tidal by confirming a link

**Use case:** [UC-001 Connect and disconnect a Tidal account](../use-cases/UC-001-connect-tidal-account.md)

> **As** an admin of an Anthology installation,
> **I want** to connect Tidal by confirming a link in my browser,
> **so that** I never enter my Tidal password in Anthology and the connection lasts.

## Acceptance criteria

1. **Link**
   - **Given** Tidal is not connected,
   - **when** I start the login,
   - **then** I get an `https` link to Tidal and see how long it is valid.
2. **Confirmed**
   - **Given** I opened the link,
   - **when** I confirm the login at Tidal,
   - **then** the source is logged in without any further step in Anthology.
3. **Expired or refused**
   - **Given** a login is pending,
   - **when** I let it expire or refuse it,
   - **then** the login says which of the two happened and I can start again.
4. **Lasting**
   - **Given** Tidal is connected,
   - **when** the service restarts or the access token runs out,
   - **then** Tidal stays connected.
5. **Outage**
   - **Given** Tidal is connected,
   - **when** Tidal is unreachable for a while,
   - **then** I do not have to log in again afterwards.

6. **Cancelled**
   - **Given** a login is pending,
   - **when** I cancel it and the link is confirmed afterwards,
   - **then** Tidal is not connected through it.
7. **Tidal not reachable**
   - **Given** Tidal cannot be reached,
   - **when** I start the login,
   - **then** I learn that it failed and why, and can start again.
8. **Access withdrawn at Tidal**
   - **Given** Tidal is connected,
   - **when** I withdraw the access in my Tidal account,
   - **then** Anthology shows that the login is missing.
9. **Secrets**
   - **Given** I send the service's log to someone for help,
   - **when** they read it,
   - **then** they find nothing that gives access to my account.

## Requirements

Change `tidal-source-service`:

- `session` – Device login at Tidal (criteria 1–3, 6, 7)
- `session` – Session kept and renewed (criteria 4, 5)
- `session` – Lost session (criteria 5, 8)
- `service` – No secrets outside the state volume (criterion 9)

## Notes

- The settings page is part of the core (core spec `sources`, Device login).
