# UC-004: Install and operate the service

- **Goal:** the service runs next to Anthology, shows its state and stays within the limits the admin has set.
- **Primary actor:** an admin of the Anthology installation.
- **Supporting actor:** the core, which finds the service and checks it regularly.
- **Scope:** installation, settings and state of this container.

## Preconditions

- Anthology runs with Podman Quadlet or Compose.

## Trigger

The admin wants to offer Tidal, or wants to know why it is not available.

## Main flow

1. The admin adds the container with its state volume and the shared imports volume, and lists its address in `ANTHOLOGY_SOURCE_SERVICES`.
2. The service starts with safe defaults.
3. The core reads what the service offers and checks its health regularly.
4. The source appears with the status "login missing"; the admin connects the account (UC-001).

## Alternative flows

- **A1 – Wrong setting:** the service does not start, and its log names the setting and the allowed values.
- **A2 – Volume not writable:** the service runs and reports the problem in its health.
- **A3 – Provider unreachable:** the service reports it in its health and stays logged in.
- **A4 – Update:** the admin starts a newer image; the session and running orders are kept.
- **A5 – Removal:** the admin removes the container; Anthology works on without the source.

## Postconditions

- **Success:** the core shows the source and its state.
- **Guarantee:** the service writes only to its two volumes and does not run as root.

## Acceptance criteria

1. **Given** a running Anthology installation, **when** the admin follows the README, **then** the source appears with "login missing" (US-007).
2. **Given** a fault (volume, provider, rate limit, login), **when** the core asks for the health, **then** the answer names it (US-008).
3. **Given** a connected account and a running order, **when** the container is replaced by a newer version, **then** both continue (US-007).

## Derived requirements

Change `tidal-source-service`:

- `service` – Interface v1
- `service` – Configuration
- `service` – Container
- `service` – Health
- `service` – Rate limits
- `downloads` – Target folder
- `downloads` – Parallel downloads
