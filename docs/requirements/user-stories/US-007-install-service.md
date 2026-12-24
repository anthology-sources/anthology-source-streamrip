# US-007: Install the service

**Use case:** [UC-004 Install and operate the service](../use-cases/UC-004-operate-service.md)

> **As** an admin of an Anthology installation,
> **I want** to add the Tidal source as a container with safe defaults,
> **so that** I can offer Tidal without risking my library, my server or my account.

## Acceptance criteria

1. **Found by the core**
   - **Given** Anthology runs with Quadlet or Compose,
   - **when** I add the container and its address as the README describes,
   - **then** the source appears in the settings with "login missing".
2. **No settings needed**
   - **Given** I set none of the optional variables,
   - **when** the service starts,
   - **then** it runs with one download at a time and at most 60 requests per minute.
3. **Own limits**
   - **Given** I set two parallel downloads,
   - **when** several orders run,
   - **then** never more than two tracks are downloaded at once.
4. **Wrong setting**
   - **Given** I set a value that is not allowed,
   - **when** the service starts,
   - **then** it stops, and the log tells me the variable and the allowed range.
5. **Limited rights**
   - **Given** the container runs,
   - **when** any order is processed,
   - **then** it does not run as root and writes only to its state volume and the order's folder.
6. **Update**
   - **Given** Tidal is connected and an order is running,
   - **when** I replace the container by a newer version,
   - **then** I do not have to log in again, and the order continues.

## Requirements

Change `tidal-source-service`:

- `service` – Interface v1 (criterion 1)
- `service` – Configuration (criteria 2–4)
- `service` – Rate limits (criterion 2)
- `downloads` – Parallel downloads (criteria 2, 3)
- `service` – Container (criterion 5)
- `downloads` – Target folder (criterion 5)
- `session` – Session kept and renewed (criterion 6)
- `downloads` – Restart (criterion 6)
