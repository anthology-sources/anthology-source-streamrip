"""A provider with fictional music, for tests and for development with a real core
(``python -m anthology_source_streamrip --fake``). It contacts nobody."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from anthology_source_streamrip.adapter.base import (
    AAC_320,
    FLAC_CD,
    DeviceLogin,
    Item,
    Kind,
    LoginState,
    Provider,
    Quality,
    Resolved,
    SearchPage,
    Track,
)
from anthology_source_streamrip.core.errors import (
    LoginRequired,
    NotFound,
    RateLimited,
    UpstreamFailed,
)

LOGIN_MINUTES = 5
PLAYLIST = "00000000-0000-4000-8000-000000000001"


def _album(
    number: int, title: str, artist: str, year: int, tracks: list[tuple[str, Quality | None]]
) -> Resolved:
    offered = [quality for _, quality in tracks]
    return Resolved(
        Item(
            ref=f"album:{number}",
            kind="album",
            title=title,
            artist=artist,
            album=None,
            year=year,
            track_count=len(tracks),
            offered=FLAC_CD if FLAC_CD in offered else AAC_320,
            url=f"https://tidal.com/album/{number}",
        ),
        [
            Track(
                ref=f"track:{number * 100 + position}",
                title=name,
                artist=artist,
                album=title,
                album_artist=artist,
                disc_number=1,
                track_number=position,
                duration_ms=(180 + position) * 1000,
                isrc=f"ZZFAK{number:02}{position:05}",
                offered=quality,
            )
            for position, (name, quality) in enumerate(tracks, 1)
        ],
    )


ALBUMS = [
    _album(
        1,
        "Leuchtturm",
        "Die Wattwanderer",
        2021,
        [("Ebbe", FLAC_CD), ("Flut", FLAC_CD), ("Springtide", None)],
    ),
    _album(2, "Kopfsteinpflaster", "Trio Laterne", 2016, [("Gasse", AAC_320), ("Markt", AAC_320)]),
]


def _single(album: Resolved, track: Track) -> Resolved:
    number = track.ref.partition(":")[2]
    item = replace(
        album.item,
        ref=track.ref,
        kind="track",
        title=track.title,
        album=album.item.title,
        track_count=1,
        offered=track.offered,
        url=f"https://tidal.com/track/{number}",
    )
    return Resolved(item, [track])


def _catalogue() -> dict[str, Resolved]:
    found = {album.item.ref: album for album in ALBUMS}
    for album in ALBUMS:
        found |= {track.ref: _single(album, track) for track in album.tracks}
    mixed = [album.tracks[0] for album in ALBUMS]
    playlist = Item(
        ref=f"playlist:{PLAYLIST}",
        kind="playlist",
        title="Küste und Stadt",
        artist=None,
        album=None,
        year=None,
        track_count=len(mixed),
        offered=FLAC_CD,
        url=f"https://tidal.com/playlist/{PLAYLIST}",
    )
    return found | {playlist.ref: Resolved(playlist, mixed)}


class FakeAdapter:
    # Not "tidal": nothing that comes from here may look like music from Tidal in a library.
    provider = Provider(name="Tidal (test data)", source="fake", short="FK")

    def __init__(self, *, logged_in: bool = False, confirm_after: float | None = None) -> None:
        """``confirm_after``: a pending login confirms itself after so many seconds."""
        self._logged_in = logged_in
        self.rate_limited_until: datetime | None = None
        self.problem: str | None = None
        self.reachable = True
        self._catalogue = _catalogue()
        self._confirm_after = confirm_after
        self._login = DeviceLogin("none")
        self._confirmed_at: datetime | None = None
        self._logins = 0

    async def open(self) -> None:
        """Nothing to open."""

    async def close(self) -> None:
        """Nothing to close."""

    # --- session

    @property
    def logged_in(self) -> bool:
        self.device_login()  # it may have confirmed itself, also when nobody asked for it
        return self._logged_in

    async def start_login(self) -> DeviceLogin:
        if self.device_login().state == "pending":
            return self._login
        if not self.reachable:
            self._login = DeviceLogin("failed", message="Tidal cannot be reached.")
            return self._login
        self._logins += 1
        now = datetime.now(UTC)
        self._login = DeviceLogin(
            "pending",
            verification_url=f"https://fake.example/link/FAKE{self._logins}",
            expires_at=now + timedelta(minutes=LOGIN_MINUTES),
            interval=2,
        )
        if self._confirm_after is not None:
            self._confirmed_at = now + timedelta(seconds=self._confirm_after)
        return self._login

    def device_login(self) -> DeviceLogin:
        if self._confirmed_at and datetime.now(UTC) >= self._confirmed_at:
            self.decide("done")
        return self._login

    def decide(self, outcome: LoginState) -> None:
        """What the person (or the clock) does with a pending login."""
        self._confirmed_at = None
        if self._login.state == "pending":
            self._login = DeviceLogin(outcome)
            self._logged_in = self._logged_in or outcome == "done"

    async def cancel_login(self) -> None:
        self.decide("none")

    async def logout(self) -> None:
        self._logged_in = False
        self._confirmed_at = None
        self._login = DeviceLogin("none")

    # --- catalogue

    def _ask(self) -> None:
        if not self.logged_in:
            raise LoginRequired("Log in to Tidal first.")
        if self.rate_limited_until and self.rate_limited_until > datetime.now(UTC):
            raise RateLimited("Tidal limits the requests.", self.rate_limited_until)
        if not self.reachable:
            raise UpstreamFailed("Tidal cannot be reached.")

    async def search(self, query: str, kinds: list[Kind], page: int, page_size: int) -> SearchPage:
        self._ask()
        words = query.casefold().strip()
        hits = [
            found.item
            for found in self._catalogue.values()
            if found.item.kind in kinds
            and words in f"{found.item.title} {found.item.artist or ''}".casefold()
        ]
        start = (page - 1) * page_size
        more = len(hits) > start + page_size
        return SearchPage(hits[start : start + page_size], page + 1 if more else None)

    async def resolve(self, ref: str) -> Resolved:
        self._ask()
        if ref not in self._catalogue:
            raise NotFound("Tidal does not have this item (any more).")
        return self._catalogue[ref]
