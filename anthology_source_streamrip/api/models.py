"""Request and answer models of the source service interface v1 (the core's
docs/architecture/source-service-api.md). Unknown fields of requests are ignored."""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Answer(BaseModel):
    """Answers are filled from the types of the adapter and of the tasks."""

    model_config = ConfigDict(from_attributes=True)


class Capabilities(Answer):
    search: bool
    video: bool
    link_patterns: list[str]
    qualities: list[str]


class LoginMethod(Answer):
    method: Literal["device"] = "device"
    fields: list[dict[str, str]] = []


class Info(Answer):
    id: str
    name: str
    interface: int
    version: str
    source: str
    short: str
    capabilities: Capabilities
    login: LoginMethod


class Health(Answer):
    ok: bool
    version: str
    logged_in: bool
    rate_limited_until: datetime | None
    message: str | None


class DeviceLogin(Answer):
    state: Literal["none", "pending", "done", "expired", "denied", "failed"]
    verification_url: str | None
    user_code: str | None
    expires_at: datetime | None
    interval: int | None
    message: str | None


class Offered(Answer):
    format: str
    lossless: bool
    bitrate_kbps: int | None
    sample_rate_hz: int
    bit_depth: int | None


class SearchResult(Answer):
    ref: str
    kind: Literal["album", "track", "playlist"]
    title: str
    artist: str | None
    album: str | None
    year: int | None
    track_count: int
    offered: Offered | None
    url: str


class SearchAnswer(Answer):
    results: list[SearchResult]
    next_page: int | None


class ResolvedTrack(Answer):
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


class ResolveAnswer(Answer):
    item: SearchResult
    tracks: list[ResolvedTrack]


class DownloadAnswer(Answer):
    task_id: str


class TaskItem(Answer):
    ref: str
    state: Literal["queued", "running", "waiting", "done", "failed"]
    progress: float
    file: str | None
    message: str | None


class TaskAnswer(Answer):
    state: Literal["running", "waiting", "done", "failed"]
    waiting_until: datetime | None
    waiting_reason: Literal["rate_limited", "login_required"] | None
    items: list[TaskItem]


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    # Unknown kinds are ignored, so a newer core may ask for more.
    kinds: list[str] = ["album", "track", "playlist"]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class ResolveRequest(BaseModel):
    url: str | None = None
    ref: str | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.url is None) == (self.ref is None):
            raise ValueError("give either url or ref")
        return self


class DownloadRequest(BaseModel):
    tracks: list[str] = Field(min_length=1)
    quality: Literal[
        "best", "flac_hires", "flac_cd", "aac_320", "mp3_320", "aac_256", "opus_160", "aac_128"
    ] = "best"
    target: str = Field(min_length=1)
