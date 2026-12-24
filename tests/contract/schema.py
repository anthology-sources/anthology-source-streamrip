"""The answers of interface v1, written from the core's docs/architecture/source-service-api.md
and not from the service's own models, until the core publishes a schema (issue #2). Strict: every
field is there, none is unknown and no type is converted."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

Quality = Literal[
    "best", "flac_hires", "flac_cd", "aac_320", "mp3_320", "aac_256", "opus_160", "aac_128"
]
HttpsUrl = Annotated[str, StringConstraints(pattern=r"^https://[^/\s]+", max_length=2048)]
Message = Annotated[str, StringConstraints(max_length=500)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Capabilities(Strict):
    search: bool
    video: bool
    link_patterns: list[str]
    qualities: list[Quality]


class DeviceMethod(Strict):
    method: Literal["device"]
    fields: Annotated[list[dict], Field(max_length=0)]


class Info(Strict):
    id: str
    name: str
    interface: Literal[1]
    version: str
    source: str
    short: Annotated[str, StringConstraints(min_length=2, max_length=2)]
    capabilities: Capabilities
    login: DeviceMethod


class Health(Strict):
    ok: bool
    version: str
    logged_in: bool
    rate_limited_until: AwareDatetime | None
    message: str | None


class DeviceLogin(Strict):
    state: Literal["none", "pending", "done", "expired", "denied", "failed"]
    verification_url: HttpsUrl | None
    user_code: Annotated[str, StringConstraints(max_length=64)] | None
    expires_at: AwareDatetime | None
    interval: Annotated[int, Field(ge=1, le=60)] | None
    message: Message | None


class Offered(Strict):
    format: Literal["flac", "alac", "aac", "mp3", "opus", "vorbis", "wav"]
    lossless: bool
    bitrate_kbps: int | None
    sample_rate_hz: int
    bit_depth: int | None


class Result(Strict):
    ref: str
    kind: Literal["album", "track", "playlist"]
    title: str
    artist: str | None
    album: str | None
    year: int | None
    track_count: int
    offered: Offered | None
    url: HttpsUrl


class Search(Strict):
    results: list[Result]
    next_page: int | None


class Track(Strict):
    ref: str
    title: str
    artist: str
    album: str
    album_artist: str
    disc_number: int
    track_number: int
    duration_ms: int | None
    isrc: str | None
    offered: Offered | None


class Resolve(Strict):
    item: Result
    tracks: list[Track]


class Download(Strict):
    task_id: str


class TaskItem(Strict):
    ref: str
    state: Literal["queued", "running", "waiting", "done", "failed"]
    progress: Annotated[float, Field(ge=0, le=1)]
    file: str | None
    message: str | None


class Task(Strict):
    state: Literal["running", "waiting", "done", "failed"]
    waiting_until: AwareDatetime | None
    waiting_reason: Literal["rate_limited", "login_required"] | None
    items: list[TaskItem]


class Error(Strict):
    error: Literal[
        "not_found",
        "unsupported_link",
        "login_required",
        "login_failed",
        "rate_limited",
        "invalid_request",
        "upstream_failed",
        "logout_incomplete",
    ]
    message: Annotated[str, StringConstraints(min_length=1)]


class RateLimited(Error):
    error: Literal["rate_limited"]
    retry_after: Annotated[int, Field(ge=1)]
