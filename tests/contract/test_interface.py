"""Every endpoint and error code of interface v1 against the contract."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from anthology_source_streamrip.adapter.fake import PLAYLIST, FakeAdapter
from anthology_source_streamrip.adapter.tidal import TidalAdapter
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings
from tests.contract import schema

DOWNLOAD = {"tracks": ["track:101"], "quality": "best", "target": "/data/imports/order"}


def valid[Model: schema.Strict](response: Response, model: type[Model], status: int = 200) -> Model:
    assert response.status_code == status, response.text
    assert response.headers["content-type"] == "application/json"
    return model.model_validate_json(response.text)


def refused(response: Response, status: int, code: str) -> schema.Error:
    error = valid(response, schema.Error, status)
    assert error.error == code
    return error


@pytest.mark.scenario("service > Interface v1 > Service described")
def test_info_describes_the_service(settings: Settings) -> None:
    client = TestClient(create_app(settings, TidalAdapter(settings)))

    info = valid(client.get("/v1/info"), schema.Info)

    assert (info.id, info.source, info.interface) == ("streamrip", "tidal", 1)
    assert info.login.method == "device"
    assert info.login.fields == []
    assert info.capabilities.video is False
    assert info.capabilities.qualities == ["best", "flac_cd", "aac_320"]


def test_test_data_does_not_pass_as_tidal(client: TestClient) -> None:
    assert valid(client.get("/v1/info"), schema.Info).source == "fake"


def test_health(client: TestClient, adapter: FakeAdapter) -> None:
    health = valid(client.get("/v1/health"), schema.Health)
    assert health.ok is True
    assert health.logged_in is True
    assert health.message is None

    adapter.rate_limited_until = datetime.now(UTC) + timedelta(minutes=1)
    health = valid(client.get("/v1/health"), schema.Health)
    assert health.rate_limited_until == adapter.rate_limited_until


def test_tidal_without_a_session(settings: Settings) -> None:
    with TestClient(create_app(settings, TidalAdapter(settings))) as client:
        health = valid(client.get("/v1/health"), schema.Health)
        assert (health.ok, health.logged_in, health.message) == (True, False, None)
        assert valid(client.get("/v1/login/device"), schema.DeviceLogin).state == "none"
        refused(client.post("/v1/search", json={"query": "x"}), 401, "login_required")
        refused(client.post("/v1/resolve", json={"ref": "album:1"}), 401, "login_required")
        assert client.delete("/v1/login/device").status_code == 204
        assert client.post("/v1/logout").status_code == 204


@pytest.mark.scenario("service > Interface v1 > Field login refused")
@pytest.mark.parametrize("body", [None, {"fields": {"username": "a", "password": "b"}}])
def test_field_login_is_refused(client: TestClient, body: dict | None) -> None:
    refused(client.post("/v1/login", json=body), 422, "invalid_request")


def test_device_login(client: TestClient, adapter: FakeAdapter) -> None:
    client.post("/v1/logout")
    assert valid(client.get("/v1/login/device"), schema.DeviceLogin).state == "none"

    started = valid(client.post("/v1/login/device"), schema.DeviceLogin)
    assert started.state == "pending"
    assert started.verification_url
    assert started.expires_at
    assert started.interval
    assert valid(client.post("/v1/login/device"), schema.DeviceLogin) == started

    adapter.decide("done")
    done = valid(client.get("/v1/login/device"), schema.DeviceLogin)
    assert done.state == "done"
    assert (done.verification_url, done.expires_at, done.interval) == (None, None, None)
    assert valid(client.get("/v1/health"), schema.Health).logged_in is True


def test_device_login_ends_without_a_session(client: TestClient, adapter: FakeAdapter) -> None:
    client.post("/v1/logout")
    for outcome in ("expired", "denied"):
        client.post("/v1/login/device")
        adapter.decide(outcome)
        assert valid(client.get("/v1/login/device"), schema.DeviceLogin).state == outcome

    client.post("/v1/login/device")
    for _ in range(2):
        response = client.delete("/v1/login/device")
        assert (response.status_code, response.content) == (204, b"")
    adapter.reachable = False
    assert valid(client.post("/v1/login/device"), schema.DeviceLogin).state == "failed"
    assert valid(client.get("/v1/health"), schema.Health).logged_in is False


def test_logout_twice(client: TestClient) -> None:
    for _ in range(2):
        response = client.post("/v1/logout")
        assert (response.status_code, response.content) == (204, b"")
    assert valid(client.get("/v1/health"), schema.Health).logged_in is False


def test_search(client: TestClient) -> None:
    body = {"query": "leuchtturm", "kinds": ["album", "track", "playlist"], "page": 1}

    answer = valid(client.post("/v1/search", json=body), schema.Search)

    assert [result.ref for result in answer.results] == ["album:1"]
    assert answer.next_page is None


def test_search_pages(client: TestClient) -> None:
    refs: list[str] = []
    page: int | None = 1
    while page:
        body = {"query": "wattwanderer", "page": page, "page_size": 3}
        answer = valid(client.post("/v1/search", json=body), schema.Search)
        refs += [result.ref for result in answer.results]
        page = answer.next_page

    assert refs == ["album:1", "track:101", "track:102", "track:103"]


@pytest.mark.scenario("catalogue > Search > Unknown kind")
def test_unknown_kinds_are_ignored(client: TestClient) -> None:
    body = {"query": "ebbe", "kinds": ["podcast", "track"], "something": "new"}

    answer = valid(client.post("/v1/search", json=body), schema.Search)

    assert [result.kind for result in answer.results] == ["track"]


@pytest.mark.parametrize(
    ("body", "tracks"),
    [
        ({"ref": "album:1"}, ["track:101", "track:102", "track:103"]),
        ({"ref": "track:201"}, ["track:201"]),
        ({"url": "https://tidal.com/browse/album/2?u"}, ["track:201", "track:202"]),
        ({"url": f"https://tidal.com/playlist/{PLAYLIST}"}, ["track:101", "track:201"]),
    ],
)
def test_resolve(client: TestClient, body: dict, tracks: list[str]) -> None:
    answer = valid(client.post("/v1/resolve", json=body), schema.Resolve)

    assert [track.ref for track in answer.tracks] == tracks
    assert answer.item.track_count == len(tracks)


def test_download_and_its_task(client: TestClient) -> None:
    body = {**DOWNLOAD, "tracks": ["track:101", "track:102"]}

    task_id = valid(client.post("/v1/download", json=body), schema.Download, 202).task_id

    task = valid(client.get(f"/v1/tasks/{task_id}"), schema.Task)
    assert [item.ref for item in task.items] == body["tracks"]
    # Downloads follow in sprint 4: the items say so instead of staying queued forever.
    assert all(item.state == "failed" and item.message for item in task.items)
    assert client.delete(f"/v1/tasks/{task_id}").status_code == 204
    valid(client.get(f"/v1/tasks/{task_id}"), schema.Task)


@pytest.mark.scenario("downloads > Cancel > Unknown task")
def test_unknown_things_are_not_found(client: TestClient) -> None:
    refused(client.delete("/v1/tasks/unknown"), 404, "not_found")
    refused(client.get("/v1/tasks/unknown"), 404, "not_found")
    refused(client.post("/v1/resolve", json={"ref": "album:9"}), 404, "not_found")
    refused(client.get("/v2/info"), 404, "not_found")


@pytest.mark.scenario("catalogue > Links > Artist link")
def test_unsupported_link(client: TestClient) -> None:
    body = {"url": "https://tidal.com/browse/artist/5"}

    refused(client.post("/v1/resolve", json=body), 422, "unsupported_link")


def test_everything_but_the_login_needs_a_session(client: TestClient) -> None:
    client.post("/v1/logout")

    refused(client.post("/v1/search", json={"query": "ebbe"}), 401, "login_required")
    refused(client.post("/v1/resolve", json={"ref": "album:1"}), 401, "login_required")
    refused(client.post("/v1/download", json=DOWNLOAD), 401, "login_required")


def test_rate_limit(client: TestClient, adapter: FakeAdapter) -> None:
    adapter.rate_limited_until = datetime.now(UTC) + timedelta(seconds=30)

    response = client.post("/v1/search", json={"query": "ebbe"})

    assert 25 <= valid(response, schema.RateLimited, 429).retry_after <= 30


def test_provider_unreachable(client: TestClient, adapter: FakeAdapter) -> None:
    adapter.reachable = False

    refused(client.post("/v1/search", json={"query": "ebbe"}), 502, "upstream_failed")


@pytest.mark.scenario("service > Interface v1 > Malformed request")
@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/v1/search", {}),
        ("/v1/search", {"query": 5}),
        ("/v1/search", {"query": "x", "page": 0}),
        ("/v1/resolve", {}),
        ("/v1/resolve", {"url": "https://tidal.com/album/1", "ref": "album:1"}),
        ("/v1/download", {"tracks": [], "quality": "best", "target": "/x"}),
        ("/v1/download", {**DOWNLOAD, "quality": "loud"}),
        ("/v1/download", {"tracks": ["track:101"], "quality": "best"}),
    ],
)
def test_malformed_requests(client: TestClient, path: str, body: dict) -> None:
    refused(client.post(path, json=body), 422, "invalid_request")


def test_malformed_requests_without_json(client: TestClient) -> None:
    refused(client.post("/v1/search"), 422, "invalid_request")
    refused(client.post("/v1/search", content=b"{nonsense"), 422, "invalid_request")
    refused(client.put("/v1/info"), 405, "invalid_request")


def test_refused_values_are_not_repeated(client: TestClient) -> None:
    response = client.post("/v1/search", json={"query": {"password": "hunter2"}})

    refused(response, 422, "invalid_request")
    assert "hunter2" not in response.text


@pytest.mark.scenario("service > Interface v1 > Unexpected error")
def test_unexpected_errors_hide_details(
    client: TestClient,
    adapter: FakeAdapter,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def broken(*_: object) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(adapter, "search", broken)

    response = client.post("/v1/search", json={"query": "ebbe"})

    refused(response, 500, "upstream_failed")
    assert "internal detail" not in response.text
    # The log says where it happened, but not the text of the error: it may hold a secret.
    assert "RuntimeError" in caplog.text
    assert "in search" in caplog.text
    assert "internal detail" not in caplog.text.replace('RuntimeError("internal detail")', "")
