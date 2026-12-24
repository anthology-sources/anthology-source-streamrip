"""The session at Tidal, against a stand-in on localhost (spec: session)."""

import asyncio
import json
import logging
import os
import stat
from collections.abc import AsyncIterator

import aiohttp
import pytest
from httpx2 import ASGITransport, AsyncClient

from anthology_source_streamrip.adapter.store import SessionStore
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings
from anthology_source_streamrip.core.errors import LoginRequired, LogoutIncomplete, UpstreamFailed
from tests.contract import schema
from tests.tidal import (
    BROKEN,
    DAY,
    DENIED,
    EXPIRED,
    INVALID_GRANT,
    PENDING,
    SLOW_DOWN,
    START,
    WEEK,
    Running,
    running,
    until,
)


@pytest.fixture
async def service(settings: Settings) -> AsyncIterator[Running]:
    async with running(settings) as service:
        yield service


def stored(settings: Settings) -> dict | None:
    file = settings.state_dir / "session.json"
    return json.loads(file.read_text()) if file.exists() else None


# --- Device login at Tidal


@pytest.mark.scenario("session > Device login at Tidal > Login confirmed")
async def test_login_without_anybody_asking(service: Running) -> None:
    service.tidal.polls = [PENDING, PENDING, "ok"]

    await service.adapter.start_login()
    await service.clock.advance(4)
    assert not service.adapter.logged_in
    await service.clock.advance(2)

    assert service.adapter.logged_in
    assert service.adapter.device_login().state == "done"
    assert service.tidal.count("poll") == 3


@pytest.mark.scenario("session > Device login at Tidal > Link without a scheme")
async def test_link_is_completed(service: Running) -> None:
    login = await service.adapter.start_login()

    assert login.verification_url == "https://link.example.com/CODE1"
    assert login.user_code is None
    assert login.interval == 2
    assert login.expires_at
    assert login.expires_at.timestamp() == START + 300


async def test_link_without_the_code_comes_with_it(service: Running) -> None:
    service.tidal.device_extra = {"verificationUriComplete": None, "interval": None}

    login = await service.adapter.start_login()

    assert (login.verification_url, login.user_code) == ("https://link.example.com", "CODE1")
    assert login.interval == 4


@pytest.mark.parametrize("link", ["http://link.example.com/X", "javascript://x/%0aalert(1)", ""])
async def test_unusable_links_fail(service: Running, link: str) -> None:
    service.tidal.device_extra = {"verificationUriComplete": link, "verificationUri": None}

    assert (await service.adapter.start_login()).state == "failed"


@pytest.mark.scenario("session > Device login at Tidal > Second start")
async def test_second_start_returns_the_pending_login(service: Running) -> None:
    first, second = await asyncio.gather(
        service.adapter.start_login(), service.adapter.start_login()
    )

    assert first == second == await service.adapter.start_login()
    assert service.tidal.count("device") == 1


@pytest.mark.scenario("session > Device login at Tidal > Login expired")
@pytest.mark.parametrize("answer", [PENDING, EXPIRED])
async def test_login_expires(service: Running, answer: tuple) -> None:
    await service.log_in()
    service.tidal.polls = [answer]

    await service.adapter.start_login()
    await service.clock.advance(300)

    assert service.adapter.device_login().state == "expired"
    assert service.adapter.logged_in


@pytest.mark.scenario("session > Device login at Tidal > Login refused")
async def test_login_refused(service: Running) -> None:
    service.tidal.polls = [DENIED]

    await service.adapter.start_login()
    await service.clock.advance(2)

    assert service.adapter.device_login().state == "denied"


@pytest.mark.scenario("session > Device login at Tidal > Tidal unreachable at the start")
@pytest.mark.parametrize("answer", [BROKEN, "html", (400, {"error": "invalid_client"})])
async def test_start_fails_with_a_message(
    service: Running, settings: Settings, answer: object
) -> None:
    service.tidal.device = answer
    transport = ASGITransport(create_app(settings, service.adapter))

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/login/device")

    assert response.status_code == 200
    login = schema.DeviceLogin.model_validate_json(response.text)
    assert login.state == "failed"
    assert login.message


async def test_failed_login_can_be_started_again(service: Running) -> None:
    service.tidal.device = BROKEN
    await service.adapter.start_login()
    assert service.adapter.problem
    service.tidal.device = "ok"

    assert (await service.adapter.start_login()).state == "pending"
    assert service.adapter.problem is None


@pytest.mark.scenario("session > Device login at Tidal > Short outage while pending")
async def test_outage_while_pending(service: Running) -> None:
    service.tidal.polls = [BROKEN, "html", "ok"]

    await service.adapter.start_login()
    await service.clock.advance(4)
    assert service.adapter.device_login().state == "pending"
    await service.clock.advance(2)

    assert service.adapter.device_login().state == "done"


async def test_slows_down_when_asked(service: Running) -> None:
    service.tidal.polls = [SLOW_DOWN, PENDING]

    await service.adapter.start_login()
    await service.clock.advance(8)
    assert service.tidal.count("poll") == 1
    await service.clock.advance(1)

    assert service.tidal.count("poll") == 2


@pytest.mark.scenario("session > Device login at Tidal > Login cancelled")
async def test_cancel_keeps_the_session(service: Running) -> None:
    await service.log_in()
    await service.adapter.start_login()

    await service.adapter.cancel_login()

    assert service.adapter.device_login().state == "none"
    assert service.adapter.logged_in


@pytest.mark.scenario("session > Device login at Tidal > Confirmed after a cancel")
async def test_confirmed_after_a_cancel(service: Running, settings: Settings) -> None:
    service.tidal.polls = ["ok"]
    await service.adapter.start_login()
    await service.adapter.cancel_login()

    await service.clock.advance(300)

    assert not service.adapter.logged_in
    assert stored(settings) is None


async def test_cancel_while_the_confirmation_arrives(service: Running) -> None:
    service.tidal.polls = ["ok"]
    await service.adapter.start_login()
    service.tidal.gate.clear()
    await service.clock.advance(2)
    await until(lambda: service.tidal.count("poll") == 1)

    await service.adapter.cancel_login()
    service.tidal.gate.set()
    await service.clock.settle()

    assert not service.adapter.logged_in


async def test_cancel_during_the_start(service: Running) -> None:
    service.tidal.gate.clear()
    start = asyncio.create_task(service.adapter.start_login())
    await until(lambda: service.tidal.count("device") == 1)

    await service.adapter.cancel_login()
    service.tidal.gate.set()

    assert (await start).state == "none"
    await service.clock.advance(10)
    assert service.tidal.count("poll") == 0


@pytest.mark.scenario("session > Device login at Tidal > Service restarted during the login")
async def test_restart_during_the_login(service: Running) -> None:
    await service.adapter.start_login()

    adapter = await service.restart()

    assert adapter.device_login().state == "none"


# --- Session kept and renewed


@pytest.mark.scenario("session > Session kept and renewed > Service restarted")
async def test_restart_keeps_the_session(service: Running) -> None:
    await service.log_in()

    adapter = await service.restart()

    assert adapter.logged_in
    await until(lambda: service.tidal.count("session") == 1)


@pytest.mark.scenario("session > Session kept and renewed > Token about to expire")
async def test_renewed_a_day_before_the_end(service: Running, settings: Settings) -> None:
    await service.log_in()
    issued = service.clock.now()

    await service.clock.advance(WEEK - DAY - 60)
    assert service.tidal.count("renew") == 0
    await service.clock.advance(60)

    assert service.tidal.count("renew") == 1
    session = stored(settings)
    assert session
    assert session["access_token"] == "SECRET-a2"
    assert session["refresh_token"] == "SECRET-r1"
    assert session["expires_at"] >= issued + 2 * WEEK - DAY - 60
    await service.clock.advance(3 * WEEK)
    assert service.adapter.logged_in


@pytest.mark.scenario("session > Session kept and renewed > Short-lived token")
async def test_short_lived_tokens_are_not_renewed_all_the_time(service: Running) -> None:
    service.tidal.lifetime = 7200
    await service.log_in()

    await service.clock.advance(3 * 3600 + 60)

    assert service.tidal.count("renew") == 3


async def test_restart_after_the_token_has_expired(service: Running) -> None:
    await service.log_in()
    await service.adapter.close()
    service.clock.time += 2 * WEEK

    adapter = await service.open()
    await until(lambda: service.tidal.count("renew") == 1)

    await service.clock.settle()
    assert adapter.logged_in


@pytest.mark.scenario("session > Session kept and renewed > Restart without network")
async def test_restart_without_network(service: Running) -> None:
    await service.log_in()
    service.tidal.accepted = 503

    adapter = await service.restart()
    await until(lambda: adapter.problem is not None)
    assert adapter.logged_in

    service.tidal.accepted = 200
    await service.clock.advance(60)
    assert service.tidal.count("session") == 2
    assert adapter.problem is None


@pytest.mark.scenario("session > Session kept and renewed > Damaged session file")
@pytest.mark.parametrize("content", ["", "{", "[]", '{"user_id": "7"}', "\x00\xff"])
async def test_damaged_file(service: Running, settings: Settings, content: str) -> None:
    await service.log_in()
    (settings.state_dir / "session.json").write_text(content)

    adapter = await service.restart()

    assert not adapter.logged_in
    await service.log_in()
    assert (await service.restart()).logged_in


@pytest.mark.scenario("session > Session kept and renewed > Write interrupted")
@pytest.mark.parametrize("step", ["fsync", "replace"])
async def test_interrupted_write(
    service: Running, settings: Settings, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    await service.log_in()
    store = SessionStore(settings.state_dir)
    session = store.load()
    assert session

    class Killed(BaseException):
        pass

    def kill(*_: object) -> None:
        raise Killed

    with monkeypatch.context() as patch:
        patch.setattr(os, step, kill)
        with pytest.raises(Killed):
            store.save(session)

    assert store.load() == session
    # What the write left behind holds tokens.
    assert [file.name for file in settings.state_dir.iterdir()] == ["session.json"]


async def test_works_when_the_session_cannot_be_stored(
    service: Running, settings: Settings
) -> None:
    settings.state_dir.rmdir()

    await service.log_in()

    assert service.adapter.logged_in


# --- Lost session


@pytest.mark.scenario("session > Lost session > Session revoked")
async def test_revoked_session(service: Running, settings: Settings) -> None:
    await service.log_in()
    service.tidal.renewals = [INVALID_GRANT]

    await service.clock.advance(WEEK - DAY)

    assert not service.adapter.logged_in
    assert stored(settings) is None
    assert not (await service.restart()).logged_in


@pytest.mark.scenario("session > Lost session > Server error during the renewal")
@pytest.mark.parametrize(
    "answer",
    [BROKEN, "html", (429, {}), (403, {"error": "blocked"}), (400, {}), (400, SLOW_DOWN[1])],
)
async def test_temporary_failure_of_a_renewal(service: Running, answer: object) -> None:
    await service.log_in()
    service.tidal.renewals = [answer, "ok"]

    await service.clock.advance(WEEK - DAY)
    assert service.adapter.logged_in
    if answer == (429, {}):
        assert service.adapter.rate_limited_until
    else:
        assert service.adapter.problem
    await service.clock.advance(60)

    assert service.tidal.count("renew") == 2
    assert service.adapter.logged_in
    assert service.adapter.problem is None


class Api:
    """A request to Tidal's API that accepts the given tokens only."""

    def __init__(self, service: Running, *accepted: str) -> None:
        self.service, self.accepted, self.calls = service, accepted, 0

    async def __call__(self) -> str:
        self.calls += 1
        await asyncio.sleep(0)
        session = self.service.adapter.session.current
        if session is None or session.access_token not in self.accepted:
            raise aiohttp.ClientResponseError(None, (), status=401)  # type: ignore[arg-type]
        return "result"


async def test_refused_access_token_is_renewed_once(service: Running) -> None:
    await service.log_in()
    api = Api(service, "SECRET-a2")
    session = service.adapter.session

    results = await asyncio.gather(session.authorized(api), session.authorized(api))

    assert results == ["result", "result"]
    assert service.tidal.count("renew") == 1


async def test_refused_renewed_token_keeps_the_session(service: Running) -> None:
    await service.log_in()
    api = Api(service)

    with pytest.raises(UpstreamFailed):
        await service.adapter.session.authorized(api)

    assert api.calls == 2
    assert service.adapter.logged_in


async def test_refused_renewal_ends_the_session(service: Running) -> None:
    await service.log_in()
    service.tidal.renewals = [INVALID_GRANT]

    with pytest.raises(LoginRequired):
        await service.adapter.session.authorized(Api(service))

    assert not service.adapter.logged_in


async def test_revoked_while_the_service_was_stopped(service: Running) -> None:
    await service.log_in()
    service.tidal.accepted, service.tidal.renewals = 401, [INVALID_GRANT]

    adapter = await service.restart()

    await until(lambda: not adapter.logged_in)


# --- Logout


@pytest.mark.scenario("session > Logout > Logged out")
async def test_logout(service: Running, settings: Settings) -> None:
    await service.log_in()

    await service.adapter.logout()

    assert not service.adapter.logged_in
    assert list(settings.state_dir.iterdir()) == []
    assert not (await service.restart()).logged_in


@pytest.mark.scenario("session > Logout > Tidal unreachable")
async def test_logout_does_not_ask_tidal(service: Running, settings: Settings) -> None:
    await service.log_in()
    asked = len(service.tidal.requests)
    await service.server.close()
    transport = ASGITransport(create_app(settings, service.adapter))

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.post("/v1/logout")).status_code == 204

    assert stored(settings) is None
    assert len(service.tidal.requests) == asked


@pytest.mark.scenario("session > Logout > Renewal running during the logout")
async def test_logout_during_a_renewal(service: Running, settings: Settings) -> None:
    await service.log_in()
    session = service.adapter.session
    assert session.current
    service.tidal.gate.clear()
    renewal = asyncio.create_task(session.renew(session.current))
    await until(lambda: service.tidal.count("renew") == 1)

    await service.adapter.logout()
    service.tidal.gate.set()

    with pytest.raises(LoginRequired):
        await renewal
    assert service.tidal.issued == 2
    assert not service.adapter.logged_in
    assert stored(settings) is None


async def test_new_login_during_a_renewal(service: Running, settings: Settings) -> None:
    await service.log_in()
    session = service.adapter.session
    old = session.current
    assert old
    service.tidal.renewals = [INVALID_GRANT]
    service.tidal.gate.clear()
    renewal = asyncio.create_task(session.renew(old))
    await until(lambda: service.tidal.count("renew") == 1)
    session._use(new := SessionStore(settings.state_dir).load())

    service.tidal.gate.set()
    await renewal

    assert session.current is new


async def test_logout_during_a_login(service: Running) -> None:
    service.tidal.polls = ["ok"]
    await service.adapter.start_login()

    await service.adapter.logout()
    await service.clock.advance(300)

    assert not service.adapter.logged_in


@pytest.mark.scenario("session > Logout > Session cannot be deleted")
@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
async def test_logout_that_cannot_delete_says_so(service: Running, settings: Settings) -> None:
    await service.log_in()
    transport = ASGITransport(create_app(settings, service.adapter))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        settings.state_dir.chmod(0o500)
        try:
            for _ in range(2):  # also when the service is logged out already
                response = await client.post("/v1/logout")
                assert response.status_code == 500
                error = schema.Error.model_validate_json(response.text)
                assert error.error == "logout_incomplete"
                assert error.message
                assert not service.adapter.logged_in
        finally:
            settings.state_dir.chmod(0o700)

        assert (await client.post("/v1/logout")).status_code == 204  # as the core repeats it
    assert stored(settings) is None


async def test_leftover_does_not_keep_the_session(service: Running, settings: Settings) -> None:
    """What cannot be deleted does not keep the rest from being deleted."""
    await service.log_in()
    (settings.state_dir / ".session.json.part").mkdir()

    with pytest.raises(LogoutIncomplete):
        await service.adapter.logout()

    assert stored(settings) is None


# --- No secrets outside the state volume


@pytest.mark.scenario("service > No secrets outside the state volume > File permissions")
async def test_file_permissions(service: Running, settings: Settings) -> None:
    leftover = settings.state_dir / ".session.json.part"
    leftover.touch(mode=0o666)
    previous = os.umask(0)
    try:
        await service.log_in()
    finally:
        os.umask(previous)

    assert stat.S_IMODE((settings.state_dir / "session.json").stat().st_mode) == 0o600


@pytest.mark.scenario("service > No secrets outside the state volume > Provider error with details")
@pytest.mark.parametrize("polls", [[DENIED], [(400, {"error": "SECRET-device-1"})], ["html"]])
async def test_refusal_does_not_quote_tidal(
    service: Running, caplog: pytest.LogCaptureFixture, polls: list
) -> None:
    caplog.set_level(logging.DEBUG)
    service.tidal.polls = polls

    await service.adapter.start_login()
    await service.clock.advance(300)

    login = service.adapter.device_login()
    assert login.state in ("denied", "failed", "expired")
    assert "SECRET" not in repr(login) + str(service.adapter.problem) + caplog.text


async def test_login_and_renewal_log_no_secrets(
    service: Running, settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """The scenario "Debug logging" also needs a download (sprint 5)."""
    caplog.set_level(logging.DEBUG)

    await service.log_in()
    service.tidal.renewals = [BROKEN, "ok", INVALID_GRANT]
    await service.clock.advance(2 * WEEK)
    assert service.tidal.count("renew") == 3
    session = SessionStore(settings.state_dir)
    (settings.state_dir / "session.json").write_text('{"access_token": "SECRET"')
    session.load()

    assert caplog.text
    assert "SECRET" not in caplog.text


async def test_streamrip_does_not_log(service: Running, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    client = service.adapter._client

    service.tidal.polls = [PENDING]
    await client._api_post(
        str(service.server.make_url("/oauth2/token")),
        {"grant_type": "x", "device_code": "SECRET"},
    )
    logging.getLogger("streamrip").error("SECRET")

    assert "SECRET" not in caplog.text


async def test_client_gets_and_loses_the_token(service: Running) -> None:
    client = service.adapter._client
    await service.log_in()
    assert client.session.headers["authorization"] == "Bearer SECRET-a1"
    assert client.config.country_code == "CH"

    await service.adapter.logout()

    assert "authorization" not in client.session.headers
    assert client.config.access_token == ""
