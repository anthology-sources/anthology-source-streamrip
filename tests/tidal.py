"""A stand-in for Tidal's login on localhost, and a clock that only the test moves."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from aiohttp import web
from aiohttp.test_utils import TestServer

from anthology_source_streamrip.adapter.tidal import TidalAdapter
from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.config import Settings

WEEK = 604_800
DAY = 86_400
START = 1_800_000_000.0

PENDING = (400, {"status": 400, "error": "authorization_pending", "sub_status": 1002})
EXPIRED = (400, {"status": 400, "error": "expired_token"})
DENIED = (400, {"status": 400, "error": "access_denied"})
SLOW_DOWN = (400, {"status": 400, "error": "slow_down"})
INVALID_GRANT = (400, {"status": 400, "error": "invalid_grant", "sub_status": 11101})
BROKEN = (503, {"status": 503})


class FakeClock(Clock):
    def __init__(self) -> None:
        self.time = START
        self._sleeping: list[tuple[float, asyncio.Future[None]]] = []
        # The background work of the service: at rest while all of it sleeps on this clock.
        self.work: Callable[[], list[asyncio.Task | None]] = list

    def now(self) -> float:
        return self.time

    async def sleep(self, seconds: float) -> None:
        wake = asyncio.get_running_loop().create_future()
        self._sleeping.append((self.time + seconds, wake))
        await wake

    async def advance(self, seconds: float) -> None:
        """Move the time to each sleeper that is due by then, one after the other."""
        end = self.time + seconds
        while True:
            await self.settle()
            due = [entry for entry in self._sleeping if entry[0] <= end and not entry[1].done()]
            if not due:
                break
            entry = min(due, key=lambda sleeper: sleeper[0])
            self._sleeping.remove(entry)
            self.time = max(self.time, entry[0])
            entry[1].set_result(None)
        self.time = end

    async def settle(self) -> None:
        """Wait until the background work is at rest, or is held up by the stand-in's gate."""
        for _ in range(200):
            await asyncio.sleep(0.001)
            busy = [task for task in self.work() if task and not task.done()]
            if len(busy) <= sum(not wake.done() for _, wake in self._sleeping):
                return


async def until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(2):
        while not condition():  # noqa: ASYNC110 - the conditions are plain state
            await asyncio.sleep(0.002)


@dataclass
class FakeTidal:
    """Answers with what the test sets; every token and device code contains SECRET."""

    # Answers to polls and renewals; the last one stays.
    polls: list[Any] = field(default_factory=lambda: [PENDING])
    renewals: list[Any] = field(default_factory=lambda: ["ok"])
    device: Any = "ok"
    device_extra: dict[str, Any] = field(default_factory=dict)
    accepted: Any = 200
    lifetime: int = WEEK
    # What the API has, by path: an answer, or a list that is given in pages.
    catalogue: dict[str, Any] = field(default_factory=dict)
    # Status and headers of the next answers of the API, before it works normally.
    trouble: list[tuple[int, dict[str, str]]] = field(default_factory=list)
    refused_tokens: set[str] = field(default_factory=set)
    # Requests wait here while it is cleared.
    gate: asyncio.Event = field(default_factory=asyncio.Event)
    requests: list[str] = field(default_factory=list)
    issued: int = 0

    def __post_init__(self) -> None:
        self.gate.set()

    def count(self, kind: str) -> int:
        return self.requests.count(kind)

    async def _answer(self, kind: str, answer: Any, ok: Callable[[], dict]) -> web.StreamResponse:
        self.requests.append(kind)
        await self.gate.wait()
        if answer == "html":
            return web.Response(text="<html>SECRET gateway</html>", content_type="text/html")
        if answer == "ok":
            return web.json_response(ok())
        status, body = answer
        return web.json_response({"error_description": "SECRET detail"} | body, status=status)

    async def device_authorization(self, _: web.Request) -> web.StreamResponse:
        def ok() -> dict:
            number = self.count("device")
            return {
                "deviceCode": f"SECRET-device-{number}",
                "userCode": f"CODE{number}",
                "verificationUri": "link.example.com",
                "verificationUriComplete": f"link.example.com/CODE{number}",
                "expiresIn": 300,
                "interval": 2,
            } | self.device_extra

        return await self._answer("device", self.device, ok)

    async def token(self, request: web.Request) -> web.StreamResponse:
        form = await request.post()
        renewal = form["grant_type"] == "refresh_token"
        answers = self.renewals if renewal else self.polls
        answer = answers.pop(0) if len(answers) > 1 else answers[0]

        def ok() -> dict:
            self.issued += 1
            tokens = {"access_token": f"SECRET-a{self.issued}", "expires_in": self.lifetime}
            person = {"user": {"userId": 7, "countryCode": "CH"}}
            return tokens if renewal else tokens | person | {"refresh_token": "SECRET-r1"}

        return await self._answer("renew" if renewal else "poll", answer, ok)

    async def sessions(self, request: web.Request) -> web.StreamResponse:
        assert request.headers["Authorization"].startswith("Bearer SECRET-a")
        self.requests.append("session")
        return web.json_response({}, status=self.accepted)

    async def api(self, request: web.Request) -> web.StreamResponse:
        path = request.match_info["path"]
        self.requests.append(path)
        await self.gate.wait()
        assert request.query["countryCode"] == "CH"
        if self.trouble:
            status, headers = self.trouble.pop(0)
            return web.json_response({"userMessage": "SECRET"}, status=status, headers=headers)
        if request.headers["Authorization"].removeprefix("Bearer ") in self.refused_tokens:
            return web.json_response({"status": 401}, status=401)
        found = self.catalogue.get(path)
        if found is None:
            return web.json_response({"status": 404, "subStatus": 2001}, status=404)
        if isinstance(found, list):
            offset, limit = int(request.query.get("offset", 0)), int(request.query["limit"])
            found = {"items": found[offset : offset + limit], "totalNumberOfItems": len(found)}
        return web.json_response(found)


@dataclass
class Running:
    """The adapter between the stand-in and the clock, restartable on the same volume."""

    settings: Settings
    tidal: FakeTidal
    clock: FakeClock
    server: TestServer
    adapter: TidalAdapter = field(init=False)

    async def open(self) -> TidalAdapter:
        self.adapter = TidalAdapter(
            self.settings,
            clock=self.clock,
            auth_url=str(self.server.make_url("/oauth2")),
            session_url=str(self.server.make_url("/sessions")),
            api_url=str(self.server.make_url("/v1")),
        )
        await self.adapter.open()
        session = self.adapter.session
        self.clock.work = lambda: [session._keeper, session._poller]
        return self.adapter

    async def restart(self) -> TidalAdapter:
        await self.adapter.close()
        return await self.open()

    async def log_in(self) -> None:
        self.tidal.polls = ["ok"]
        await self.adapter.start_login()
        await self.clock.advance(2)
        await until(lambda: self.adapter.logged_in)
        self.tidal.polls = [PENDING]


@asynccontextmanager
async def running(settings: Settings) -> AsyncIterator[Running]:
    tidal = FakeTidal()
    app = web.Application()
    app.router.add_post("/oauth2/device_authorization", tidal.device_authorization)
    app.router.add_post("/oauth2/token", tidal.token)
    app.router.add_get("/sessions", tidal.sessions)
    app.router.add_get("/v1/{path:.*}", tidal.api)
    async with TestServer(app) as server:
        service = Running(settings, tidal, FakeClock(), server)
        await service.open()
        try:
            yield service
        finally:
            tidal.gate.set()
            await service.adapter.close()
