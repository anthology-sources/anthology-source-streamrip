"""Links to Tidal."""

import pytest

from anthology_source_streamrip.adapter.links import ref_of

PLAYLIST = "1b418bb8-90a7-4f87-901d-707993838346"


@pytest.mark.parametrize(
    ("url", "ref"),
    [
        ("https://tidal.com/browse/album/123?u", "album:123"),
        ("https://tidal.com/album/123/", "album:123"),
        ("https://www.tidal.com/album/123", "album:123"),
        ("https://listen.tidal.com/track/456", "track:456"),
        ("https://tidal.com/track/456?utm_source=share&x=1", "track:456"),
        (f"https://tidal.com/browse/playlist/{PLAYLIST.upper()}", f"playlist:{PLAYLIST}"),
    ],
)
def test_supported(url: str, ref: str) -> None:
    assert ref_of(url) == ref


@pytest.mark.parametrize(
    "url",
    [
        "https://tidal.com/browse/artist/5",
        "https://tidal.com.example.org/album/123",
        "https://example.org/https://tidal.com/album/123",
        "https://user@tidal.com/album/123",
        "http://tidal.com/album/123",
        "https://tidal.com/album/abc",
        "https://tidal.com/album/123\n",
        "",
    ],
)
def test_unsupported(url: str) -> None:
    assert ref_of(url) is None
