"""Tidal through streamrip. The downloads follow in sprint 5 (docs/sprint-plan.md)."""

import asyncio
import logging
from collections.abc import Coroutine
from datetime import datetime
from typing import Any

import aiohttp
from streamrip.client import tidal as streamrip_tidal
from streamrip.client.tidal import TidalClient
from streamrip.config import Config
from streamrip.exceptions import NonStreamableError

from anthology_source_streamrip.adapter.auth import SESSION_URL, TidalAuth
from anthology_source_streamrip.adapter.base import (
    DeviceLogin,
    Kind,
    Provider,
    Resolved,
    SearchPage,
)
from anthology_source_streamrip.adapter.catalogue import Catalogue
from anthology_source_streamrip.adapter.limits import Limits
from anthology_source_streamrip.adapter.session import LOGGED_OUT, UNREACHABLE, TidalSession
from anthology_source_streamrip.adapter.store import Session, SessionStore
from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.config import Settings
from anthology_source_streamrip.core.errors import LoginRequired, NotFound, UpstreamFailed

# The core waits ten seconds for an answer.
ANSWER_SECONDS = 8.5
# How much of that a request may wait for the budget.
PATIENCE = 5.0


class TidalAdapter:
    provider = Provider(name="Tidal", source="tidal", short="TD")

    def __init__(
        self,
        settings: Settings,
        *,
        clock: Clock | None = None,
        auth_url: str | None = None,
        session_url: str = SESSION_URL,
        api_url: str | None = None,
    ) -> None:
        """The addresses are replaced in tests only."""
        # streamrip logs the device code, tokens and whole answers (issue #7). Its errors reach
        # this package as exceptions, so nothing is lost without its log.
        logging.getLogger("streamrip").disabled = True
        self._settings = settings
        self._clock = clock or Clock()
        self._urls = {"url": auth_url, "session_url": session_url}
        self._api_url = api_url or streamrip_tidal.BASE
        self._limits = Limits(self._clock, settings.requests_per_minute)
        self._catalogue = Catalogue(self._get, self._clock, settings.requests_per_minute)
        self._session: TidalSession | None = None

    async def open(self) -> None:
        config = Config.defaults()
        # Its own limiter allows twice as many requests in the first minute; ``Limits`` counts.
        config.session.downloads.requests_per_minute = 0
        self._client = TidalClient(config)
        self._client.session = await self._client.get_session()
        # Without the authorization header of the client's own session.
        self._http = aiohttp.ClientSession()
        self._session = TidalSession(
            SessionStore(self._settings.state_dir),
            TidalAuth(self._http, self._limits, **self._urls),
            self._clock,
            self._authorize,
        )
        self._session.open()

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            await self._http.close()
            await self._client.session.close()

    def _authorize(self, session: Session | None) -> None:
        """Hand the session to streamrip's client."""
        if session is None or session.user_id != self._client.config.user_id:
            self._catalogue.forget()
        config = self._client.config
        config.user_id = session.user_id if session else ""
        config.country_code = session.country_code if session else ""
        config.access_token = session.access_token if session else ""
        self._client.logged_in = session is not None
        if session:
            self._client._update_authorization_from_config()
        else:
            self._client.session.headers.pop("authorization", None)

    # --- session

    @property
    def session(self) -> TidalSession:
        if self._session is None:
            raise RuntimeError("the adapter is not open")
        return self._session

    @property
    def logged_in(self) -> bool:
        return self._session is not None and self._session.current is not None

    @property
    def problem(self) -> str | None:
        return self._session.problem if self._session else None

    @property
    def rate_limited_until(self) -> datetime | None:
        return self._limits.until

    async def start_login(self) -> DeviceLogin:
        return await self.session.start_login()

    def device_login(self) -> DeviceLogin:
        return self.session.login

    async def cancel_login(self) -> None:
        await self.session.cancel_login()

    async def logout(self) -> None:
        await self.session.logout()

    # --- catalogue

    async def search(self, query: str, kinds: list[Kind], page: int, page_size: int) -> SearchPage:
        return await self._in_time(self._catalogue.search(query, kinds, page, page_size))

    async def resolve(self, ref: str) -> Resolved:
        return await self._in_time(self._catalogue.resolve(ref))

    async def _in_time[T](self, work: Coroutine[Any, Any, T]) -> T:
        try:
            if not self.logged_in:
                raise LoginRequired(LOGGED_OUT)
            self._limits.check()  # also for results that are still known
            async with asyncio.timeout(ANSWER_SECONDS):
                return await work
        except TimeoutError:
            self.session.problem = UNREACHABLE
            raise UpstreamFailed("Tidal did not answer in time.") from None
        finally:
            work.close()

    async def _get(self, path: str, **params: Any) -> dict[str, Any]:
        """An answer of Tidal's API. Nothing of an answer gets into an error."""

        async def request() -> Any:
            await self._limits.slot(PATIENCE)
            return await self._client._api_request(path, dict(params), base=self._api_url)

        try:
            answer = await self.session.authorized(request)
        except NonStreamableError:  # streamrip's error for 404
            self._reached()
            raise NotFound("Tidal does not have this item (any more).") from None
        except aiohttp.ClientResponseError as error:
            if error.status == 429:
                raise self._limits.limited(error.headers) from None
            self._reached()
            if error.status >= 500:
                self.session.problem = UNREACHABLE
            raise UpstreamFailed("Tidal answered with an error.") from None
        except (aiohttp.ClientError, TimeoutError, ValueError):
            self.session.problem = UNREACHABLE
            raise UpstreamFailed(UNREACHABLE) from None
        self._reached()
        if not isinstance(answer, dict):
            raise UpstreamFailed("Tidal gave an answer that the service does not understand.")
        return answer

    def _reached(self) -> None:
        self.session.problem = None
        self._limits.answered()
