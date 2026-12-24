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

## Requirements

Change `tidal-source-service`:

- `session` – Device login at Tidal (criteria 1–3)
- `session` – Session kept and renewed (criteria 4, 5)
- `session` – Lost session (criterion 5)
- `service` – No secrets outside the state volume

## Notes

- The settings page is part of the core (core spec `sources`, Device login).
