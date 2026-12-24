# Spec Delta

## ADDED Requirements

### Requirement: Search
The service SHALL search albums, tracks and playlists and SHALL return the results of the requested kinds page by page, each at most once. It MAY limit the results to the first 100 per kind, and keep them for up to five minutes. A playlist MAY have `offered` `null` here, since Tidal does not name the quality of its tracks.

#### Scenario: Exactly one hit
- **WHEN** Tidal has exactly one album for the query
- **THEN** the result contains this album

#### Scenario: Next page
- **WHEN** a search with 45 results is read with a page size of 20
- **THEN** the pages contain 20, 20 and 5 different results
- **AND** `next_page` is `null` on the third

#### Scenario: More hits than the limit
- **WHEN** Tidal has more than 100 albums for the query
- **THEN** the first 100 can be read page by page, and `next_page` is `null` on the last of these pages

#### Scenario: Nothing found
- **WHEN** Tidal has no hit for the query
- **THEN** the answer is an empty list with `next_page` `null`

#### Scenario: Several kinds
- **WHEN** albums and tracks are requested
- **THEN** the first page contains results of both kinds, if both have any

#### Scenario: Unknown kind
- **WHEN** a kind is requested that the service does not know
- **THEN** it is ignored

### Requirement: Links
The service SHALL resolve links to albums, tracks and playlists of `tidal.com`, `www.tidal.com` and `listen.tidal.com`, with and without `/browse` and with any query parameters, and its `link_patterns` SHALL match exactly the links it resolves. It MUST NOT request a pasted address itself.

#### Scenario: Shared link
- **WHEN** `https://tidal.com/browse/album/123?u` is resolved
- **THEN** the album 123 is returned

#### Scenario: Track and playlist links
- **WHEN** `https://listen.tidal.com/track/456` or a link to a playlist is resolved
- **THEN** the track or the playlist is returned

#### Scenario: Artist link
- **WHEN** a link to an artist is resolved
- **THEN** the answer is `422` with `unsupported_link`

#### Scenario: Look-alike host
- **WHEN** `https://tidal.com.example.org/album/123` is resolved
- **THEN** the answer is `422` with `unsupported_link` and no request is sent

#### Scenario: Item of a link gone
- **WHEN** a supported link leads to an album that Tidal no longer has
- **THEN** the answer is `404` with `not_found`

### Requirement: Resolved tracks
Resolving SHALL return all tracks of the item in their order, whatever their number, with ISRC and duration as far as Tidal knows them. Videos SHALL be left out. Tracks that are not available for the account SHALL be returned with `offered` `null`.

#### Scenario: Long playlist
- **WHEN** a playlist with 250 tracks is resolved
- **THEN** 250 tracks are returned in the order of the playlist

#### Scenario: Playlist with videos
- **WHEN** a playlist with ten tracks and two videos is resolved
- **THEN** the ten tracks are returned

#### Scenario: Unavailable track
- **WHEN** an album contains a track that the account cannot stream
- **THEN** the track is returned with `offered` `null`

#### Scenario: Missing ISRC
- **WHEN** Tidal gives no ISRC for a track
- **THEN** the track is returned with `isrc` `null`

#### Scenario: Unknown item
- **WHEN** a ref is resolved that Tidal does not know
- **THEN** the answer is `404` with `not_found`

### Requirement: Honest offered quality
`offered` SHALL describe the best quality the service can deliver for the item, not the best quality Tidal advertises.

#### Scenario: Hi-res at Tidal
- **WHEN** Tidal lists a track as hi-res and the service can get it in CD quality at best
- **THEN** `offered` is FLAC with 16 bit and 44,100 Hz

#### Scenario: Lossy track
- **WHEN** Tidal has a track only as AAC with 320 kbit/s
- **THEN** `offered` is AAC, not lossless, with 320 kbit/s

### Requirement: Answers in time
Search and resolve SHALL answer within nine seconds, since the core waits ten; if Tidal has not delivered by then, the answer SHALL be `upstream_failed`. If the request budget is used up for longer than that, the answer SHALL be `rate_limited`. A list that needs more requests than the budget of a minute SHALL be refused with `upstream_failed` and a message that says so.

#### Scenario: Tidal hangs
- **WHEN** Tidal does not answer a search
- **THEN** the service answers with `upstream_failed` within nine seconds

#### Scenario: Budget used up during a search
- **WHEN** a search arrives and the next request may be sent only after 50 seconds
- **THEN** the answer is `rate_limited` with these seconds in `retry_after`

#### Scenario: List too long
- **WHEN** a playlist with 9,000 tracks is resolved with the default setting
- **THEN** the answer is `upstream_failed` with a message that the list is too long
