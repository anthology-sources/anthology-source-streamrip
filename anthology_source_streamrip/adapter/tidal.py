"""Tidal through streamrip. The catalogue follows in sprint 3 and the downloads in sprint 5
(docs/sprint-plan.md); until then a search fails with a message."""

import logging
from datetime import datetime

import aiohttp
from streamrip.client.tidal import TidalClient
from streamrip.config import Config

from anthology_source_streamrip.adapter.auth import SESSION_URL, TidalAuth
from anthology_source_streamrip.adapter.base import (
    DeviceLogin,
    Kind,
    Provider,
    Resolved,
    SearchPage,
)
from anthology_source_streamrip.adapter.session import LOGGED_OUT, TidalSession
from anthology_source_streamrip.adapter.store import Session, SessionStore
from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.config import Settings
from anthology_source_streamrip.core.errors import LoginRequired, UpstreamFailed

NOT_YET = "This version of the service cannot search Tidal yet."


class TidalAdapter:
    provider = Provider(name="Tidal", source="tidal", short="TD")
    rate_limited_until: datetime | None = None

    def __init__(
        self,
        settings: Settings,
        *,
        clock: Clock | None = None,
        auth_url: str | None = None,
        session_url: str = SESSION_URL,
    ) -> None:
        """The addresses are replaced in tests only."""
        # streamrip logs the device code, tokens and whole answers (issue #7). Its errors reach
        # this package as exceptions, so nothing is lost without its log.
        logging.getLogger("streamrip").disabled = True
        self._settings = settings
        self._clock = clock or Clock()
        self._urls = {"url": auth_url, "session_url": session_url}
        self._session: TidalSession | None = None

    async def open(self) -> None:
        config = Config.defaults()
        config.session.downloads.requests_per_minute = self._settings.requests_per_minute
        self._client = TidalClient(config)
        self._client.session = await self._client.get_session()
        # Without the authorization header of the client's own session.
        self._http = aiohttp.ClientSession()
        self._session = TidalSession(
            SessionStore(self._settings.state_dir),
            TidalAuth(self._http, **self._urls),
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
        raise self._not_yet()

    async def resolve(self, ref: str) -> Resolved:
        raise self._not_yet()

    def _not_yet(self) -> Exception:
        return UpstreamFailed(NOT_YET) if self.logged_in else LoginRequired(LOGGED_OUT)
