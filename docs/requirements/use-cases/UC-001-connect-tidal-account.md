# UC-001: Connect and disconnect a Tidal account

- **Goal:** the installation can use Tidal with the account of its owner, and can stop using it at any time without leaving a usable session behind.
- **Primary actor:** an admin of the Anthology installation.
- **Supporting actors:** the core, which calls the service and shows its answers; Tidal, which confirms the login.
- **Scope:** the session of this service. One installation has one Tidal session, shared by its users.

## Background

Tidal is connected by a device login: the service requests a link, the admin confirms it in a browser, and the service receives tokens. The tokens stay in the service (contract, Rules; core ADR 0017).

## Preconditions

- The service is installed, has its state volume and is listed in `ANTHOLOGY_SOURCE_SERVICES`.
- The admin has a Tidal account whose subscription allows streaming.

## Trigger

An admin starts the login in the source settings, because Tidal is new or its status is "login missing".

## Main flow

1. The core asks the service to start a device login.
2. The service requests a link from Tidal and answers with it and its expiry.
3. The admin opens the link and confirms the login at Tidal.
4. The service, which asks Tidal regularly meanwhile, receives the session and stores it in its state volume.
5. The service reports the login as done and itself as logged in. The source becomes available to all users.
6. The service renews the session by itself before it expires, also after restarts.

## Alternative flows

- **A1 – Login already pending:** a second start returns the same link.
- **A2 – Not confirmed in time or refused:** the login ends as expired or denied. An existing session stays valid.
- **A3 – Tidal not reachable at the start:** the login ends as failed with a message; the admin can try again.
- **A4 – Cancelled:** the admin cancels; a later confirmation at Tidal has no effect.
- **A5 – Service restarted during the login:** no login is pending any more; the admin starts again.
- **A6 – Disconnect:** the admin logs the service out. It deletes the stored session and cancels a pending login, also when Tidal is unreachable. Running downloads wait for the next login.
- **A7 – Session revoked at Tidal:** the service notices it with the next request or renewal and reports that it is logged out.
- **A8 – Tidal not reachable during a renewal:** the service stays logged in and tries again later.

## Postconditions

- **Success:** the service is logged in and stays so across restarts, or, after a logout, holds nothing of the session.
- **Guarantee:** no answer, message or log contains tokens or the device code.

## Acceptance criteria

1. **Given** a fresh installation, **when** an admin starts the login and confirms the link, **then** a search on Tidal gives results without any further step (US-001).
2. **Given** a connected account, **when** the service restarts and eight days pass, **then** the account is still connected (US-001).
3. **Given** any failed, refused, expired or cancelled login, **when** the admin starts again, **then** a new link is given (US-001).
4. **Given** a connected account, **when** the admin logs out, **then** the state volume holds no tokens and a search is refused with "login required" (US-002).
5. **Given** the complete log of these steps, **when** it is searched for the tokens and the device code, **then** none is found (US-001).

## Derived requirements

Change `tidal-source-service`:

- `session` – Device login at Tidal
- `session` – Session kept and renewed
- `session` – Lost session
- `session` – Logout
- `service` – No secrets outside the state volume
