"""Tidal's answers in the types of the service. Nothing is taken for granted: a field that is
missing or has another type than expected must not make a whole search fail."""

from typing import Any

from anthology_source_streamrip.adapter.base import AAC_320, FLAC_CD, Item, Kind, Quality, Track

AAC_96 = Quality("aac", False, 96, 44_100, None)
# What the service can get, not what Tidal has: streamrip knows no lossless hi-res (issue #9).
OFFERED = {
    "LOW": AAC_96,
    "HIGH": AAC_320,
    "LOSSLESS": FLAC_CD,
    "HI_RES": FLAC_CD,
    "HI_RES_LOSSLESS": FLAC_CD,
}
UNKNOWN = "Unknown"


def item(kind: Kind, data: dict[str, Any], tracks: list[Track] | None = None) -> Item | None:
    """A search result, or None if it has no usable id. ``tracks`` are known after resolving."""
    own_id = _text(data.get("uuid" if kind == "playlist" else "id"))
    if own_id is None:
        return None
    # A playlist does not say what its tracks are offered in.
    offered = None if kind == "playlist" else _offered(data)
    if tracks is not None:
        qualities = [track.offered for track in tracks if track.offered]
        offered = max(qualities, key=_rank, default=None)
        count = len(tracks)
    else:
        count = 1 if kind == "track" else number(data.get("numberOfTracks")) or 0
    album = _dict(data.get("album")) if kind == "track" else {}
    return Item(
        ref=f"{kind}:{own_id.lower()}",
        kind=kind,
        title=_title(data),
        artist=None if kind == "playlist" else artist(data),
        album=_title(album) if album else None,
        year=_year(album if kind == "track" else data) if kind != "playlist" else None,
        track_count=count,
        offered=offered,
        url=f"https://tidal.com/{kind}/{own_id.lower()}",
    )


def track(data: dict[str, Any], album: dict[str, Any] | None = None) -> Track | None:
    """``album``: Tidal's answer for the album, if it is known; a track names only its title."""
    own_id = _text(data.get("id"))
    if own_id is None:
        return None
    performer = artist(data) or UNKNOWN
    album = album if album is not None else _dict(data.get("album"))
    seconds = number(data.get("duration"))
    return Track(
        ref=f"track:{own_id}",
        title=_title(data),
        artist=performer,
        album=_title(album),
        album_artist=artist(album) or performer,
        disc_number=number(data.get("volumeNumber")) or 1,
        track_number=number(data.get("trackNumber")) or 1,
        duration_ms=seconds * 1000 if seconds else None,
        isrc=_text(data.get("isrc")),
        offered=_offered(data),
    )


def artist(data: dict[str, Any]) -> str | None:
    """All artists, as streamrip writes them into tags."""
    listed = data.get("artists")
    names = [_text(_dict(one).get("name")) for one in listed] if isinstance(listed, list) else []
    return ", ".join(name for name in names if name) or _text(_dict(data.get("artist")).get("name"))


def _title(data: dict[str, Any]) -> str:
    title, version = _text(data.get("title")) or UNKNOWN, _text(data.get("version"))
    if version and version.casefold() not in title.casefold():
        return f"{title} ({version})"
    return title


def _offered(data: dict[str, Any]) -> Quality | None:
    """None: the account cannot stream it."""
    if data.get("allowStreaming") is False or data.get("streamReady") is False:
        return None
    return OFFERED.get(str(data.get("audioQuality")))


def _rank(quality: Quality) -> tuple[bool, int]:
    return quality.lossless, quality.bitrate_kbps or 0


def _year(data: dict[str, Any]) -> int | None:
    year = (_text(data.get("releaseDate")) or "")[:4]
    return int(year) if len(year) == 4 and year.isdecimal() else None


def _text(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, str | int):
        return None
    return str(value).strip() or None


def number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}
