"""What the service needs from a provider. Only this package knows streamrip (design decision 1
of tidal-source-service); the other packages use the types below and the errors of ``core``."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

Kind = Literal["album", "track", "playlist"]
KINDS: tuple[Kind, ...] = ("album", "track", "playlist")
LoginState = Literal["none", "pending", "done", "expired", "denied", "failed"]


@dataclass(frozen=True)
class Provider:
    """How the core shows the source."""

    name: str
    source: str
    short: str


@dataclass(frozen=True)
class Quality:
    format: Literal["flac", "alac", "aac", "mp3", "opus", "vorbis", "wav"]
    lossless: bool
    bitrate_kbps: int | None
    sample_rate_hz: int
    bit_depth: int | None


FLAC_CD = Quality("flac", True, None, 44_100, 16)
AAC_320 = Quality("aac", False, 320, 44_100, None)


@dataclass(frozen=True)
class Item:
    """An album, a track or a playlist in search results."""

    ref: str
    kind: Kind
    title: str
    artist: str | None
    album: str | None
    year: int | None
    track_count: int
    offered: Quality | None
    url: str


@dataclass(frozen=True)
class Track:
    ref: str
    title: str
    artist: str
    album: str
    album_artist: str
    disc_number: int
    track_number: int
    duration_ms: int | None
    isrc: str | None
    # None: not available for the account.
    offered: Quality | None


@dataclass(frozen=True)
class SearchPage:
    results: list[Item]
    next_page: int | None


@dataclass(frozen=True)
class Resolved:
    item: Item
    tracks: list[Track]


@dataclass(frozen=True)
class DeviceLogin:
    """The latest device login; link, code, expiry and interval only while it is pending."""

    state: LoginState
    verification_url: str | None = None
    user_code: str | None = None
    expires_at: datetime | None = None
    interval: int | None = None
    message: str | None = None


class Adapter(Protocol):
    """A provider. Methods raise the errors of ``core.errors``."""

    provider: Provider

    # Known without asking the provider, for ``GET /v1/health``.
    @property
    def logged_in(self) -> bool: ...
    @property
    def rate_limited_until(self) -> datetime | None: ...
    @property
    def problem(self) -> str | None: ...

    # Around the running service: background work, connections.
    async def open(self) -> None: ...
    async def close(self) -> None: ...

    async def start_login(self) -> DeviceLogin: ...
    def device_login(self) -> DeviceLogin: ...
    async def cancel_login(self) -> None: ...
    async def logout(self) -> None: ...

    async def search(
        self, query: str, kinds: list[Kind], page: int, page_size: int
    ) -> SearchPage: ...
    async def resolve(self, ref: str) -> Resolved: ...
