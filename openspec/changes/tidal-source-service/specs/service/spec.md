# Spec Delta

## ADDED Requirements

### Requirement: Interface v1
The service SHALL implement every endpoint of the core's source service interface v1 that applies to a service with a device login, including the optional cancelling of tasks, and SHALL answer every error in the form and with the codes of the contract.

#### Scenario: Service described
- **WHEN** the core requests `GET /v1/info`
- **THEN** the answer names the id `streamrip`, the source `tidal`, interface 1, the login method `device` with no fields, no video, and the qualities `best`, `flac_cd` and `aac_320`

#### Scenario: Field login refused
- **WHEN** `POST /v1/login` is called
- **THEN** the answer is `422` with `invalid_request`

#### Scenario: Malformed request
- **WHEN** a request body is missing a required field or has a wrong type
- **THEN** the answer is a status of at least 400 with `invalid_request` and a message, in the error form of the contract

#### Scenario: Unexpected error
- **WHEN** handling a request fails unexpectedly
- **THEN** the answer has the error form of the contract and contains no internal details

### Requirement: Health
`GET /v1/health` SHALL answer without contacting the provider and SHALL report the login state, the end of a current rate limit, and in `message` whether the provider could not be reached at the last attempt.

#### Scenario: Provider unreachable
- **WHEN** the last request to Tidal failed because it could not be reached
- **THEN** the health answer comes at once, with a message that says so
- **AND** `logged_in` is unchanged

#### Scenario: Health during downloads
- **WHEN** a download is running or its connection has stalled
- **THEN** the health request is answered within one second

#### Scenario: Rate limit active
- **WHEN** Tidal has reported a rate limit that has not ended
- **THEN** `rate_limited_until` names its end

### Requirement: Configuration
The service SHALL be configured only by environment variables: the port (`ANTHOLOGY_SOURCE_PORT`, default 8420), the requests per minute (`ANTHOLOGY_SOURCE_REQUESTS_PER_MINUTE`, 1 to 60, default 60), the parallel downloads (`ANTHOLOGY_SOURCE_PARALLEL_DOWNLOADS`, 1 to 4, default 1) and the log level (`ANTHOLOGY_SOURCE_LOG_LEVEL`, default `info`). It SHALL start without any of them. Other mount points MAY be set for development.

#### Scenario: Defaults
- **WHEN** the service starts without any of these variables
- **THEN** it listens on port 8420 and uses the defaults

#### Scenario: Value out of range
- **WHEN** the service is started with 10 tracks at the same time
- **THEN** it does not start, and the log names the variable and the allowed range

### Requirement: Container
The service SHALL run as a container without root rights and SHALL write only to its state volume and the imports volume. A volume it cannot write to SHALL be reported in the log and in the `message` of `GET /v1/health`.

#### Scenario: Rootless container
- **WHEN** the image is started with both volumes and a read-only root file system
- **THEN** `GET /v1/health` answers and the process does not run as root

#### Scenario: Imports volume not writable
- **WHEN** the imports volume is missing or read-only
- **THEN** the service runs, and the health message names the problem

### Requirement: Rate limits
The service SHALL send at most 60 requests per minute to the provider's API by default (configurable), shared by all functions. When the provider reports a rate limit, the service SHALL NOT contact its API before the time the provider names or, if it names none, before a waiting time that starts at 60 seconds and doubles up to 15 minutes.

#### Scenario: Search during a rate limit
- **WHEN** a search arrives while a rate limit is active
- **THEN** the answer is `rate_limited` with the remaining seconds in `retry_after`
- **AND** no request is sent to Tidal

#### Scenario: Request budget used up
- **WHEN** more than 60 requests to Tidal are due within a minute with the default setting
- **THEN** the further ones are sent later, and at most 60 were sent in that minute

#### Scenario: Provider names no time
- **WHEN** Tidal answers with a rate limit twice in a row without a time
- **THEN** the service waits 60 seconds after the first and 120 seconds after the second

### Requirement: No secrets outside the state volume
Tokens and device codes SHALL be stored only in the state volume, in files that only the service's user can read, and MUST NOT appear in any answer, message or log at any log level.

#### Scenario: Debug logging
- **WHEN** the service runs with debug logging and a login, a renewal and a download take place
- **THEN** the log contains neither tokens nor the device code

#### Scenario: Provider error with details
- **WHEN** Tidal refuses a login and its answer contains the device code
- **THEN** the message of the service describes the failure without it

#### Scenario: File permissions
- **WHEN** the session is stored
- **THEN** its file can be read and written by the service's user only
