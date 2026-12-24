"""The three requests of Tidal's device login (OAuth 2.0 device flow, RFC 8628).

streamrip has functions for them, but they drop the expiry of the link and do not tell a refusal
from a temporary failure (issue #1). This module uses streamrip's client data and reads the
answers itself. Nothing of an answer gets into an error or a log: it may contain secrets."""

from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

import aiohttp
from streamrip.client import tidal as streamrip_tidal

from anthology_source_streamrip.adapter.limits import Limits
from anthology_source_streamrip.adapter.store import Session

SCOPE = "r_usr+w_usr+w_sub"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
SESSION_URL = "https://api.tidal.com/v1/sessions"
TIMEOUT = aiohttp.ClientTimeout(total=8)
# The core waits ten seconds for the start of a login; everything else is tried again later.
PATIENCE = 1.0
DAY = 86_400
CLIENT = aiohttp.encode_basic_auth(streamrip_tidal.CLIENT_ID, streamrip_tidal.CLIENT_SECRET)
# If the answer names none (streamrip assumes the same).
LINK_SECONDS = 300
POLL_SECONDS = 4
# Error codes for "not now" that may come with a status of 400.
TEMPORARY = ("temporarily_unavailable", "server_error", "slow_down")


class Unavailable(Exception):
    """Tidal could not be reached, or failed for a reason that may pass."""


class Refused(Exception):
    """Tidal refused definitely."""


@dataclass(frozen=True)
class Link:
    """A login that waits for the person."""

    device_code: str = field(repr=False)
    url: str
    user_code: str | None
    seconds: float
    interval: int


Outcome = Literal["pending", "slow_down", "expired", "denied", "failed"]


class TidalAuth:
    """Every function may also raise RateLimited."""

    def __init__(
        self,
        http: aiohttp.ClientSession,
        limits: Limits,
        *,
        url: str | None = None,
        session_url: str = SESSION_URL,
    ) -> None:
        self._http = http
        self._limits = limits
        self._url = url or streamrip_tidal.AUTH_URL
        self._session_url = session_url

    async def start(self) -> Link:
        status, answer = await self._post(
            "device_authorization", {"client_id": streamrip_tidal.CLIENT_ID, "scope": SCOPE}
        )
        complete = _https(answer.get("verificationUriComplete"))
        url = complete or _https(answer.get("verificationUri"))
        code = answer.get("deviceCode")
        if status != 200 or not code or not url:
            raise Refused
        return Link(
            device_code=str(code),
            url=url,
            user_code=None if complete else str(answer.get("userCode") or "") or None,
            seconds=_positive(answer.get("expiresIn")) or LINK_SECONDS,
            interval=min(60, max(1, round(_positive(answer.get("interval")) or POLL_SECONDS))),
        )

    async def poll(self, link: Link, now: float) -> Session | Outcome:
        status, answer = await self._post(
            "token",
            {
                "client_id": streamrip_tidal.CLIENT_ID,
                "device_code": link.device_code,
                "grant_type": DEVICE_GRANT,
                "scope": SCOPE,
            },
            with_secret=True,
        )
        if status == 200:
            person = answer.get("user")
            person = person if isinstance(person, dict) else {}
            return _session(answer, answer, person.get("userId"), person.get("countryCode"), now)
        error = answer.get("error")
        # 1002: Tidal's own number for "not confirmed yet", which streamrip relies on.
        if error == "authorization_pending" or answer.get("sub_status") == 1002:
            return "pending"
        if error == "slow_down":
            return "slow_down"
        if error == "expired_token":
            return "expired"
        if error == "access_denied":
            return "denied"
        return "failed"

    async def renew(self, session: Session, now: float) -> Session:
        status, answer = await self._post(
            "token",
            {
                "client_id": streamrip_tidal.CLIENT_ID,
                "refresh_token": session.refresh_token,
                "grant_type": "refresh_token",
                "scope": SCOPE,
            },
            with_secret=True,
        )
        if status == 200:
            tokens = {"refresh_token": session.refresh_token} | answer
            return _session(answer, tokens, session.user_id, session.country_code, now)
        # Only an answer of the login itself is definite, not one of something in between.
        if status in (400, 401) and answer.get("error") and answer["error"] not in TEMPORARY:
            raise Refused
        raise Unavailable

    async def accepts(self, session: Session) -> bool:
        """Whether Tidal still accepts the access token."""
        await self._limits.slot(PATIENCE)
        try:
            async with self._http.get(
                self._session_url,
                headers={"Authorization": f"Bearer {session.access_token}"},
                timeout=TIMEOUT,
            ) as response:
                if response.status == 429:
                    raise self._limits.limited(response.headers)
                self._limits.answered()
                if response.status == 200:
                    return True
                if response.status == 401:
                    return False
        except (aiohttp.ClientError, TimeoutError):
            pass
        raise Unavailable

    async def _post(
        self, path: str, data: dict[str, str], *, with_secret: bool = False
    ) -> tuple[int, dict[str, Any]]:
        await self._limits.slot(PATIENCE)
        try:
            async with self._http.post(
                f"{self._url}/{path}",
                data=data,
                headers={"Authorization": CLIENT} if with_secret else None,
                timeout=TIMEOUT,
            ) as response:
                status = response.status
                if status == 429:
                    raise self._limits.limited(response.headers)
                self._limits.answered()
                answer = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            raise Unavailable from error
        if status >= 500 or not isinstance(answer, dict):
            raise Unavailable
        return status, answer


def _session(
    answer: dict[str, Any], tokens: dict[str, Any], user_id: Any, country_code: Any, now: float
) -> Session:
    access, refresh = tokens.get("access_token"), tokens.get("refresh_token")
    seconds = _positive(answer.get("expires_in"))
    if not (access and refresh and user_id and country_code and seconds):
        raise Unavailable
    return Session(
        user_id=str(user_id),
        country_code=str(country_code),
        access_token=str(access),
        refresh_token=str(refresh),
        expires_at=now + seconds,
        renew_at=now + seconds - min(DAY, seconds / 2),
    )


def _positive(value: Any) -> float | None:
    number = isinstance(value, int | float) and not isinstance(value, bool)
    return float(value) if number and value > 0 else None


def _https(value: Any) -> str | None:
    """An absolute https address; Tidal gives its links without a scheme."""
    text = str(value or "").strip()
    if not text:
        return None
    if "://" not in text:
        text = f"https://{text}"
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    return text if parts.scheme == "https" and parts.hostname and len(text) <= 2048 else None
