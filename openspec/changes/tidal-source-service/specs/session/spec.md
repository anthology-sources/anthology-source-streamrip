# Spec Delta

## ADDED Requirements

### Requirement: Device login at Tidal
The service SHALL log in to Tidal with a device login and SHALL ask Tidal for the outcome by itself, at the interval Tidal allows, until the login is confirmed, refused, expired or cancelled.

#### Scenario: Login confirmed
- **WHEN** the person confirms the link while nobody calls `GET /v1/login/device`
- **THEN** the service is logged in and the login is `done`

#### Scenario: Link without a scheme
- **WHEN** Tidal gives the link as `link.tidal.com/ABCDE`
- **THEN** `verification_url` is `https://link.tidal.com/ABCDE`

#### Scenario: Second start
- **WHEN** a login is started while one is pending
- **THEN** the pending login is returned and Tidal is not asked for a new one

#### Scenario: Login expired
- **WHEN** the link is not confirmed before it expires
- **THEN** the login is `expired`
- **AND** a session that existed before is still valid

#### Scenario: Login refused
- **WHEN** Tidal reports that the login was refused
- **THEN** the login is `denied`

#### Scenario: Tidal unreachable at the start
- **WHEN** a login is started and Tidal cannot be reached
- **THEN** the answer is `200` with the state `failed` and a message

#### Scenario: Short outage while pending
- **WHEN** one request for the outcome fails because Tidal cannot be reached
- **THEN** the login stays `pending` and the service asks again

#### Scenario: Login cancelled
- **WHEN** a pending login is cancelled
- **THEN** the login is `none`, and a session that existed before is still valid

#### Scenario: Service restarted during the login
- **WHEN** the service restarts while a login is pending
- **THEN** the login is `none`

#### Scenario: Confirmed after a cancel
- **WHEN** a login is cancelled and the link is confirmed afterwards
- **THEN** the service does not become logged in through it

### Requirement: Session kept and renewed
The service SHALL keep its session in the state volume across restarts and SHALL renew it at least one day before the access token expires, or after half its time if it is valid for less than two days. A stored session MUST always be complete: an interrupted write SHALL leave the previous one usable.

#### Scenario: Service restarted
- **WHEN** the service restarts with a stored session
- **THEN** it reports `logged_in` as `true` without a new login

#### Scenario: Token about to expire
- **WHEN** the access token expires in less than one day
- **THEN** the service renews the session and stores the new tokens

#### Scenario: Write interrupted
- **WHEN** the service is killed while it stores renewed tokens
- **THEN** it finds a complete session at the next start

#### Scenario: Short-lived token
- **WHEN** Tidal gives access tokens that are valid for two hours
- **THEN** the service renews the session once per hour

#### Scenario: Restart without network
- **WHEN** the service starts with a stored session and Tidal is unreachable
- **THEN** it reports `logged_in` as `true` and checks the session later

#### Scenario: Damaged session file
- **WHEN** the stored session cannot be read
- **THEN** the service starts and reports `logged_in` as `false`

### Requirement: Lost session
The service SHALL report `logged_in` as `false` only when there is no session or Tidal has refused it definitely. Temporary failures (network errors, server errors, rate limits) MUST NOT end the session.

#### Scenario: Session revoked
- **WHEN** Tidal refuses the renewal because the session was revoked
- **THEN** `logged_in` is `false` and the stored session is deleted

#### Scenario: Server error during the renewal
- **WHEN** Tidal answers a renewal with a server error
- **THEN** `logged_in` stays `true` and the renewal is tried again later

#### Scenario: Access token refused early
- **WHEN** Tidal refuses the access token during a search
- **THEN** the service renews the session once and repeats the request
- **AND** only a refused renewal ends the session

### Requirement: Logout
A logout SHALL delete the stored session and cancel a pending login without depending on Tidal. As long as anything of the session is stored after that, the answer SHALL be `logout_incomplete`, and every further logout SHALL try the deletion again.

#### Scenario: Logged out
- **WHEN** the service is logged out and restarted
- **THEN** no session is stored and `logged_in` is `false`

#### Scenario: Tidal unreachable
- **WHEN** a logout is requested while Tidal cannot be reached
- **THEN** the answer is `204` and the session is deleted

#### Scenario: Session cannot be deleted
- **WHEN** a logout is requested while the state volume is read-only
- **THEN** the answer is `500` with `logout_incomplete`, and `logged_in` is `false`
- **AND** a repeated logout answers `204` once the volume is writable again

#### Scenario: Renewal running during the logout
- **WHEN** a renewal ends successfully after the logout
- **THEN** its tokens are discarded and the service stays logged out
