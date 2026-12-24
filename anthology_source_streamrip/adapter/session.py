"""The session at Tidal: device login, renewal, loss and logout (spec: session)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import aiohttp

from anthology_source_streamrip.adapter.auth import Link, Refused, TidalAuth, Unavailable
from anthology_source_streamrip.adapter.base import DeviceLogin
from anthology_source_streamrip.adapter.store import Session, SessionStore
from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.errors import (
    LoginRequired,
    LogoutIncomplete,
    RateLimited,
    UpstreamFailed,
)

logger = logging.getLogger(__name__)

UNREACHABLE = "Tidal cannot be reached."
LOGGED_OUT = "Log in to Tidal first."
# Pauses after temporary failures of a check or a renewal.
RETRY_SECONDS, RETRY_MAX = 60.0, 3600.0
# Long waits are cut, because timers stand still while the computer sleeps.
WAIT_MAX = 3600.0
# What a login does when Tidal asks for fewer requests (RFC 8628).
SLOW_DOWN_SECONDS = 5


class TidalSession:
    """Every change of the session gets a new number; work that ends under another number than it
    began (a renewal overtaken by a logout) throws its result away."""

    def __init__(
        self,
        store: SessionStore,
        auth: TidalAuth,
        clock: Clock,
        changed: Callable[[Session | None], None],
    ) -> None:
        self._store = store
        self._auth = auth
        self._clock = clock
        self._changed = changed
        self._number = 0
        self._renewing = asyncio.Lock()
        self._starting = asyncio.Lock()
        self._keeper: asyncio.Task[None] | None = None
        self._poller: asyncio.Task[None] | None = None
        self.current: Session | None = None
        self.login = DeviceLogin("none")
        # What went wrong at the last contact with Tidal, for the health.
        self.problem: str | None = None

    # --- lifetime

    def open(self) -> None:
        if session := self._store.load():
            self._use(session, check=True)

    async def close(self) -> None:
        await _stop(self._keeper, self._poller)

    def _use(self, session: Session | None, *, check: bool = False) -> None:
        self._number += 1
        self.current = session
        self._changed(session)
        if self._keeper:
            self._keeper.cancel()
        self._keeper = asyncio.create_task(self._keep(check)) if session else None

    def _save(self, session: Session) -> None:
        try:
            self._store.save(session)
        except OSError as error:
            # It works until the next restart; the health names the volume.
            logger.error("The session cannot be stored (%s).", error.strerror)

    # --- device login

    async def start_login(self) -> DeviceLogin:
        async with self._starting:
            if self.login.state == "pending":
                return self.login
            self.login = started = DeviceLogin("none")
            try:
                link = await self._auth.start()
            except Unavailable:
                self.problem = UNREACHABLE
                message = UNREACHABLE
            except RateLimited as error:
                message = str(error)
            except Refused:
                message = "Tidal refused to start a login."
            else:
                self.problem = None
                if self.login is not started:  # cancelled or logged out meanwhile
                    return self.login
                ends = self._clock.now() + link.seconds
                self.login = DeviceLogin(
                    "pending",
                    verification_url=link.url,
                    user_code=link.user_code,
                    expires_at=datetime.fromtimestamp(ends, UTC),
                    interval=link.interval,
                )
                self._poller = asyncio.create_task(self._poll(link, ends))
                return self.login
            logger.warning("A login failed: %s", message)
            if self.login is started:
                self.login = DeviceLogin("failed", message=message)
            return self.login

    async def _poll(self, link: Link, ends: float) -> None:
        """Ask Tidal until the login has ended. A cancel stops this task."""
        interval = link.interval
        while (left := ends - self._clock.now()) > 0:
            await self._clock.sleep(min(interval, left))
            try:
                outcome = await self._auth.poll(link, self._clock.now())
            except Unavailable:
                self.problem = UNREACHABLE
                continue
            except RateLimited:
                continue
            self.problem = None
            if outcome == "slow_down":
                interval += SLOW_DOWN_SECONDS
            elif isinstance(outcome, Session):
                self._save(outcome)
                self._use(outcome)
                self.login = DeviceLogin("done")
                logger.info("Logged in to Tidal.")
                return
            elif outcome != "pending":
                message = "Tidal ended the login with an error." if outcome == "failed" else None
                self.login = DeviceLogin(outcome, message=message)
                logger.info("The login at Tidal ended: %s.", outcome)
                return
        self.login = DeviceLogin("expired")
        logger.info("The login at Tidal ended: expired.")

    async def cancel_login(self) -> None:
        """End a pending login; the outcome of one that has ended stays readable."""
        poller, self._poller = self._poller, None
        await _stop(poller)
        # A new object also tells a login that is just being started that it was cancelled.
        if self.login.state in ("none", "pending"):
            self.login = DeviceLogin("none")

    # --- logout

    async def logout(self) -> None:
        await self.cancel_login()
        self.login = DeviceLogin("none")
        self._use(None)
        self.problem = None
        try:
            self._store.delete()
        except OSError as error:
            logger.error("The stored session cannot be deleted (%s).", error.strerror)
            raise LogoutIncomplete("The stored session could not be deleted.") from error
        logger.info("Logged out of Tidal.")

    # --- renewal

    async def _keep(self, check: bool) -> None:
        """Renew the session in time, for as long as there is one."""
        pause = RETRY_SECONDS
        while session := self.current:
            wait = session.renew_at - self._clock.now()
            try:
                if check and wait > 0:
                    if not await self._auth.accepts(session):
                        await self.renew(session)
                    self.problem = None
                    check = False
                elif wait > 0:
                    await self._clock.sleep(min(wait, WAIT_MAX))
                else:
                    await self.renew(session)
                    check = False
                pause = RETRY_SECONDS
            except LoginRequired:
                return
            except (Unavailable, UpstreamFailed, RateLimited) as error:
                if not isinstance(error, RateLimited):  # the health reports its end
                    self.problem = UNREACHABLE
                await self._clock.sleep(pause)
                pause = min(pause * 2, RETRY_MAX)

    async def renew(self, stale: Session) -> None:
        """Replace ``stale`` by a session with new tokens, once for all who ask at the same time."""
        async with self._renewing:
            if self.current is None:
                raise LoginRequired(LOGGED_OUT)
            if self.current is not stale:
                return
            number = self._number
            try:
                session = await self._auth.renew(stale, self._clock.now())
            except Unavailable as error:
                self.problem = UNREACHABLE
                raise UpstreamFailed(UNREACHABLE) from error
            except Refused:
                session = None
            if number != self._number:
                if self.current:  # a new login was faster
                    return
                raise LoginRequired(LOGGED_OUT)
            if session is None:
                self._lose()
                raise LoginRequired(LOGGED_OUT)
            self.problem = None
            # The keeper goes on with the new session; it may be the caller.
            self.current = session
            self._changed(session)
            self._save(session)
            logger.info("Renewed the session at Tidal.")

    def _lose(self) -> None:
        logger.warning("Tidal ended the session; a new login is needed.")
        self._number += 1
        self.current = None
        self._changed(None)
        try:
            self._store.delete()
        except OSError as error:
            logger.error("The stored session cannot be deleted (%s).", error.strerror)

    async def authorized[T](self, call: Callable[[], Awaitable[T]]) -> T:
        """The result of a request to Tidal's API. If Tidal refuses the access token, the session
        is renewed once and the request repeated."""
        if (session := self.current) is None:
            raise LoginRequired(LOGGED_OUT)
        try:
            return await call()
        except aiohttp.ClientResponseError as error:
            if error.status != 401:
                raise
        await self.renew(session)
        try:
            return await call()
        except aiohttp.ClientResponseError as error:
            if error.status != 401:
                raise
            raise UpstreamFailed("Tidal refused the request.") from None


async def _stop(*tasks: asyncio.Task[None] | None) -> None:
    running = [task for task in tasks if task and not task.done()]
    for task in running:
        task.cancel()
    await asyncio.gather(*running, return_exceptions=True)
