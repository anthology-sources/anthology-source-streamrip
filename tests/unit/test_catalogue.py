"""Search and resolve against a stand-in for Tidal (spec: catalogue)."""

import re
import time
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx2 import ASGITransport, AsyncClient, Response

from anthology_source_streamrip.adapter import tidal as tidal_module
from anthology_source_streamrip.adapter.links import PATTERN
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings
from tests.contract import schema
from tests.tidal import INVALID_GRANT, Running, running

PLAYLIST = "1b418bb8-90a7-4f87-901d-707993838346"
CD = schema.Offered(
    format="flac", lossless=True, bitrate_kbps=None, sample_rate_hz=44100, bit_depth=16
)
AAC = schema.Offered(
    format="aac", lossless=False, bitrate_kbps=320, sample_rate_hz=44100, bit_depth=None
)


def album(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "id": number,
        "title": f"Album {number}",
        "version": None,
        "numberOfTracks": 2,
        "numberOfVideos": 0,
        "releaseDate": "2019-05-03",
        "artist": {"id": 1, "name": "Nordlicht"},
        "artists": [{"id": 1, "name": "Nordlicht"}],
        "audioQuality": "LOSSLESS",
        "allowStreaming": True,
        "streamReady": True,
        "url": f"http://www.tidal.com/album/{number}",
    } | changes


def track(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "id": number,
        "title": f"Track {number}",
        "version": None,
        "duration": 200,
        "trackNumber": number % 100,
        "volumeNumber": 1,
        "isrc": f"ZZFAK{number:07}",
        "artist": {"id": 1, "name": "Nordlicht"},
        "artists": [{"id": 1, "name": "Nordlicht"}],
        "album": {"id": 7, "title": "Album 7"},
        "audioQuality": "LOSSLESS",
        "allowStreaming": True,
        "streamReady": True,
    } | changes


def playlist(**changes: Any) -> dict[str, Any]:
    return {
        "uuid": PLAYLIST,
        "title": "Unterwegs",
        "numberOfTracks": 2,
        "numberOfVideos": 0,
        "creator": {"id": 5},
    } | changes


def entries(*tracks: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"item": one, "type": "track"} for one in tracks]


@pytest.fixture
async def service(settings: Settings) -> AsyncIterator[Running]:
    async with running(settings) as service:
        await service.log_in()
        service.tidal.requests.clear()
        yield service


@pytest.fixture
async def client(service: Running, settings: Settings) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(create_app(settings, service.adapter))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def search(client: AsyncClient, query: str = "x", **body: Any) -> schema.Search:
    response = await client.post("/v1/search", json={"query": query} | body)
    assert response.status_code == 200, response.text
    return schema.Search.model_validate_json(response.text)


async def resolve(client: AsyncClient, ref: str) -> schema.Resolve:
    body = {"url": ref} if ref.startswith("https:") else {"ref": ref}
    response = await client.post("/v1/resolve", json=body)
    assert response.status_code == 200, response.text
    return schema.Resolve.model_validate_json(response.text)


def refused(response: Response, status: int, code: str) -> schema.Error:
    assert response.status_code == status, response.text
    assert "SECRET" not in response.text
    model = schema.RateLimited if code == "rate_limited" else schema.Error
    error = model.model_validate_json(response.text)
    assert error.error == code
    return error


# --- Search


@pytest.mark.scenario("catalogue > Search > Exactly one hit")
async def test_single_hit(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/albums"] = [album(7, version="Deluxe")]

    answer = await search(client, kinds=["album"])

    assert answer.next_page is None
    assert answer.results == [
        schema.Result(
            ref="album:7",
            kind="album",
            title="Album 7 (Deluxe)",
            artist="Nordlicht",
            album=None,
            year=2019,
            track_count=2,
            offered=CD,
            url="https://tidal.com/album/7",
        )
    ]


@pytest.mark.scenario("catalogue > Search > Next page")
async def test_pages(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/albums"] = [album(number) for number in range(1, 46)]

    pages = [await search(client, kinds=["album"], page=page, page_size=20) for page in (1, 2, 3)]

    assert [len(page.results) for page in pages] == [20, 20, 5]
    assert [page.next_page for page in pages] == [2, 3, None]
    refs = [result.ref for page in pages for result in page.results]
    assert refs == [f"album:{number}" for number in range(1, 46)]
    assert service.tidal.requests == ["search/albums"]


@pytest.mark.scenario("catalogue > Search > More hits than the limit")
async def test_first_hundred(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/albums"] = [album(number) for number in range(1, 251)]

    pages = [await search(client, kinds=["album"], page=page, page_size=40) for page in (1, 2, 3)]

    assert [len(page.results) for page in pages] == [40, 40, 20]
    assert pages[-1].next_page is None
    beyond = await search(client, kinds=["album"], page=4, page_size=40)
    assert (beyond.results, beyond.next_page) == ([], None)


@pytest.mark.scenario("catalogue > Search > Nothing found")
async def test_nothing_found(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {f"search/{kind}s": [] for kind in ("album", "track", "playlist")}

    answer = await search(client)

    assert (answer.results, answer.next_page) == ([], None)


@pytest.mark.scenario("catalogue > Search > Several kinds")
async def test_kinds_take_turns(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {
        "search/albums": [album(number) for number in range(1, 31)],
        "search/tracks": [track(9)],
        "search/playlists": [playlist()],
    }

    first = await search(client, page_size=20)
    second = await search(client, page=2, page_size=20)

    assert [result.kind for result in first.results[:3]] == ["album", "track", "playlist"]
    assert len({result.ref for result in first.results + second.results}) == 32
    assert first.results[1].album == "Album 7"
    # What its tracks are offered in is known after resolving it.
    assert first.results[2].offered is None


@pytest.mark.scenario("catalogue > Search > Unknown kind")
async def test_unknown_kind(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/tracks"] = [track(9)]

    answer = await search(client, kinds=["podcast", "track"])

    assert [result.ref for result in answer.results] == ["track:9"]
    assert (await search(client, kinds=["podcast"])).results == []


async def test_repeated_and_unusable_hits(service: Running, client: AsyncClient) -> None:
    broken = {"id": 8, "title": 5, "artists": "?", "releaseDate": "soon", "numberOfTracks": "2"}
    service.tidal.catalogue["search/albums"] = [album(7), None, {}, album(7), broken]

    answer = await search(client, kinds=["album"])

    assert [result.ref for result in answer.results] == ["album:7", "album:8"]


async def test_results_are_kept_for_a_while(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/albums"] = [album(7)]
    await search(client, kinds=["album"])
    await search(client, query=" x ", kinds=["album"])
    assert len(service.tidal.requests) == 1

    await service.clock.advance(301)
    await search(client, kinds=["album"])
    assert len(service.tidal.requests) == 2

    await service.adapter.logout()
    refused(await client.post("/v1/search", json={"query": "x"}), 401, "login_required")
    await service.log_in()
    await search(client, kinds=["album"])
    assert service.tidal.count("search/albums") == 3


# --- Links and resolved tracks


@pytest.mark.scenario("catalogue > Links > Shared link")
async def test_shared_link(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {
        "albums/123": album(123, artists=[{"name": "Nordlicht"}, {"name": "Ebbe"}]),
        "albums/123/items": entries(track(1), track(2, volumeNumber=2, version="Live")),
    }

    answer = await resolve(client, "https://tidal.com/browse/album/123?u")

    assert answer.item.ref == "album:123"
    assert answer.item.track_count == 2
    assert answer.tracks[1] == schema.Track(
        ref="track:2",
        title="Track 2 (Live)",
        artist="Nordlicht",
        album="Album 123",
        album_artist="Nordlicht, Ebbe",
        disc_number=2,
        track_number=2,
        duration_ms=200_000,
        isrc="ZZFAK0000002",
        offered=CD,
    )


@pytest.mark.scenario("catalogue > Links > Track and playlist links")
async def test_track_and_playlist_links(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {
        "tracks/456": track(456),
        "albums/7": album(7, artists=[{"name": "Various Artists"}]),
        f"playlists/{PLAYLIST}": playlist(),
        f"playlists/{PLAYLIST}/items": entries(track(456), track(5, audioQuality="HIGH")),
    }

    single = await resolve(client, "https://listen.tidal.com/track/456")
    listed = await resolve(client, f"https://tidal.com/playlist/{PLAYLIST.upper()}")

    assert (single.item.ref, single.item.album, single.item.year) == ("track:456", "Album 7", 2019)
    assert [one.album_artist for one in single.tracks] == ["Various Artists"]
    assert (listed.item.ref, listed.item.offered) == (f"playlist:{PLAYLIST}", CD)
    assert [one.ref for one in listed.tracks] == ["track:456", "track:5"]
    for result in (single.item, listed.item):
        assert re.match(PATTERN, result.url)


async def test_track_without_its_album(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["tracks/456"] = track(456)

    answer = await resolve(client, "track:456")

    assert (answer.tracks[0].album, answer.tracks[0].album_artist) == ("Album 7", "Nordlicht")


@pytest.mark.scenario("catalogue > Links > Artist link")
@pytest.mark.scenario("catalogue > Links > Look-alike host")
@pytest.mark.parametrize(
    "url", ["https://tidal.com/browse/artist/5", "https://tidal.com.example.org/album/123"]
)
async def test_unsupported_links(service: Running, client: AsyncClient, url: str) -> None:
    refused(await client.post("/v1/resolve", json={"url": url}), 422, "unsupported_link")

    assert service.tidal.requests == []


@pytest.mark.scenario("catalogue > Links > Item of a link gone")
async def test_item_of_a_link_gone(client: AsyncClient) -> None:
    response = await client.post("/v1/resolve", json={"url": "https://tidal.com/album/123"})

    refused(response, 404, "not_found")


@pytest.mark.scenario("catalogue > Resolved tracks > Unknown item")
@pytest.mark.parametrize("ref", ["album:1", "track:1", f"playlist:{PLAYLIST}"])
async def test_unknown_item(service: Running, client: AsyncClient, ref: str) -> None:
    refused(await client.post("/v1/resolve", json={"ref": ref}), 404, "not_found")
    assert service.adapter.problem is None


@pytest.mark.parametrize("ref", ["", "album:", "album:../users/7", "video:1", "album:1?x=1"])
async def test_strange_refs_reach_nobody(service: Running, client: AsyncClient, ref: str) -> None:
    refused(await client.post("/v1/resolve", json={"ref": ref}), 404, "not_found")
    assert service.tidal.requests == []


@pytest.mark.scenario("catalogue > Resolved tracks > Long playlist")
@pytest.mark.parametrize("total_named", [True, False])
async def test_long_playlist(service: Running, client: AsyncClient, total_named: bool) -> None:
    items = entries(*(track(number) for number in range(1, 251)))
    path = f"playlists/{PLAYLIST}"
    service.tidal.catalogue |= {path: playlist(numberOfTracks=250), f"{path}/items": items}
    if not total_named:
        get = service.adapter._catalogue._get

        async def without_total(path: str, **params: Any) -> dict[str, Any]:
            answer = await get(path, **params)
            answer.pop("totalNumberOfItems", None)
            return answer

        service.adapter._catalogue._get = without_total

    answer = await resolve(client, f"playlist:{PLAYLIST}")

    assert [one.ref for one in answer.tracks] == [f"track:{number}" for number in range(1, 251)]
    assert answer.item.track_count == 250


@pytest.mark.scenario("catalogue > Answers in time > List too long")
async def test_endless_playlist(service: Running, client: AsyncClient) -> None:
    path = f"playlists/{PLAYLIST}"
    service.tidal.catalogue |= {
        path: playlist(numberOfTracks=9000),
        f"{path}/items": {"items": entries(track(1)), "totalNumberOfItems": 9000},
    }

    response = await client.post("/v1/resolve", json={"ref": f"playlist:{PLAYLIST}"})

    assert "too long" in refused(response, 502, "upstream_failed").message
    assert len(service.tidal.requests) == 2


@pytest.mark.scenario("catalogue > Resolved tracks > Playlist with videos")
async def test_playlist_with_videos(service: Running, client: AsyncClient) -> None:
    video = {"item": {"id": 99, "title": "Video"}, "type": "video"}
    items = [video, *entries(*(track(number) for number in range(1, 11))), video]
    path = f"playlists/{PLAYLIST}"
    service.tidal.catalogue |= {path: playlist(), f"{path}/items": items}

    answer = await resolve(client, f"playlist:{PLAYLIST}")

    assert [one.ref for one in answer.tracks] == [f"track:{number}" for number in range(1, 11)]


@pytest.mark.scenario("catalogue > Resolved tracks > Unavailable track")
@pytest.mark.scenario("catalogue > Resolved tracks > Missing ISRC")
async def test_unavailable_track_and_missing_isrc(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {
        "albums/7": album(7),
        "albums/7/items": entries(
            track(1, isrc=None), track(2, allowStreaming=False), track(3, streamReady=False)
        ),
    }

    answer = await resolve(client, "album:7")

    assert [one.offered for one in answer.tracks] == [CD, None, None]
    assert [one.isrc for one in answer.tracks] == [None, "ZZFAK0000002", "ZZFAK0000003"]
    assert answer.item.offered == CD


# --- Honest offered quality


@pytest.mark.scenario("catalogue > Honest offered quality > Hi-res at Tidal")
@pytest.mark.scenario("catalogue > Honest offered quality > Lossy track")
async def test_offered_quality(service: Running, client: AsyncClient) -> None:
    names = ["HI_RES_LOSSLESS", "HI_RES", "LOSSLESS", "HIGH", "SOMETHING_NEW"]
    service.tidal.catalogue["search/tracks"] = [
        track(number, audioQuality=name) for number, name in enumerate(names, 1)
    ]

    answer = await search(client, kinds=["track"])

    assert [result.offered for result in answer.results] == [CD, CD, CD, AAC, None]


# --- Answers in time


@pytest.mark.scenario("catalogue > Answers in time > Tidal hangs")
async def test_tidal_hangs(
    service: Running, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert tidal_module.ANSWER_SECONDS < 9
    monkeypatch.setattr(tidal_module, "ANSWER_SECONDS", 0.1)
    service.tidal.gate.clear()

    started = time.monotonic()
    response = await client.post("/v1/search", json={"query": "x"})

    refused(response, 502, "upstream_failed")
    assert time.monotonic() - started < 1


# --- Rate limits, health, session


async def health(client: AsyncClient) -> schema.Health:
    return schema.Health.model_validate_json((await client.get("/v1/health")).text)


@pytest.mark.scenario("service > Rate limits > Search during a rate limit")
@pytest.mark.scenario("service > Health > Rate limit active")
async def test_rate_limit(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue["search/albums"] = [album(7)]
    await search(client, kinds=["album"])
    # The remaining seconds of an answer are counted from the real time.
    service.clock.time = time.time()
    service.tidal.trouble = [(429, {"Retry-After": "90"})]
    refused(await client.post("/v1/resolve", json={"ref": "album:7"}), 429, "rate_limited")
    service.tidal.requests.clear()

    # Also for results that are still known.
    response = await client.post("/v1/search", json={"query": "x", "kinds": ["album"]})

    error = refused(response, 429, "rate_limited")
    assert isinstance(error, schema.RateLimited)
    assert 80 <= error.retry_after <= 90
    until = (await health(client)).rate_limited_until
    assert until
    assert abs(until.timestamp() - service.clock.now() - 90) < 1
    # The login keeps the pause as well.
    assert (await service.adapter.start_login()).state == "failed"
    assert service.tidal.requests == []

    service.clock.time += 90
    await search(client, kinds=["album"])
    assert (await health(client)).rate_limited_until is None


@pytest.mark.scenario("catalogue > Answers in time > Budget used up during a search")
async def test_login_and_search_share_the_budget(settings: Settings) -> None:
    async with running(settings.model_copy(update={"requests_per_minute": 3})) as service:
        await service.log_in()  # two requests
        service.tidal.catalogue |= {"search/albums": [], "search/tracks": []}
        await service.adapter.search("x", ["album"], 1, 20)

        transport = ASGITransport(create_app(settings, service.adapter))
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/v1/search", json={"query": "x", "kinds": ["track"]})
            refused(response, 429, "rate_limited")
            assert (await health(client)).rate_limited_until is None

        assert len(service.tidal.requests) == 3


@pytest.mark.scenario("service > Health > Provider unreachable")
async def test_unreachable(service: Running, client: AsyncClient) -> None:
    service.tidal.trouble = [(503, {})]
    refused(await client.post("/v1/resolve", json={"ref": "track:7"}), 502, "upstream_failed")
    assert (await health(client)).message

    await service.server.close()
    refused(await client.post("/v1/search", json={"query": "x"}), 502, "upstream_failed")

    answer = await health(client)
    assert answer.message
    assert answer.logged_in is True


async def test_unusable_answer(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {"search/albums": {"message": "SECRET"}, "tracks/1": {"x": "SECRET"}}

    response = await client.post("/v1/search", json={"query": "x", "kinds": ["album"]})
    refused(response, 502, "upstream_failed")
    refused(await client.post("/v1/resolve", json={"ref": "track:1"}), 502, "upstream_failed")


@pytest.mark.scenario("session > Lost session > Access token refused early")
async def test_access_token_refused_early(service: Running, client: AsyncClient) -> None:
    service.tidal.catalogue |= {"search/albums": [album(7)], "search/tracks": [track(9)]}
    service.tidal.refused_tokens = {"SECRET-a1"}

    answer = await search(client, kinds=["album", "track"])

    assert len(answer.results) == 2
    assert service.tidal.count("renew") == 1

    service.tidal.refused_tokens = {"SECRET-a2"}
    service.tidal.renewals = [INVALID_GRANT]
    refused(await client.post("/v1/search", json={"query": "y"}), 401, "login_required")
    assert not service.adapter.logged_in
