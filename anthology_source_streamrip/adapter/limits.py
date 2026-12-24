"""How often Tidal is asked (spec: service, Rate limits): the budget of requests per minute, and
the pauses that Tidal asks for. Every request to Tidal takes a slot here first."""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.errors import RateLimited

logger = logging.getLogger(__name__)

MINUTE = 60.0
# Pauses when Tidal names no time.
PAUSE_SECONDS, PAUSE_MAX = 60.0, 900.0
# A longer time in an answer is taken for a mistake.
NAMED_MAX = 7 * 86_400.0


class Limits:
    def __init__(self, clock: Clock, per_minute: int) -> None:
        self._clock = clock
        self.per_minute = per_minute
        # When the latest requests were sent or will be, in order.
        self._slots: list[float] = []
        self._until = 0.0
        self._pause = PAUSE_SECONDS

    @property
    def until(self) -> datetime | None:
        """The end of the pause that Tidal asked for, or None if there is none now."""
        active = self._until > self._clock.now()
        return datetime.fromtimestamp(self._until, UTC) if active else None

    def check(self) -> None:
        if until := self.until:
            raise RateLimited("Tidal limits the requests at the moment.", until)

    async def slot(self, patience: float) -> None:
        """Wait until a request may be sent. If that takes longer than ``patience`` seconds or
        Tidal has asked for a pause, raise RateLimited instead."""
        self.check()
        now = self._clock.now()
        self._slots = [slot for slot in self._slots if slot > now - MINUTE]
        due = now
        if len(self._slots) >= self.per_minute:
            due = max(now, self._slots[-self.per_minute] + MINUTE)
        if due - now > patience:
            raise RateLimited(
                "Too many requests to Tidal at the moment.", datetime.fromtimestamp(due, UTC)
            )
        self._slots.append(due)
        if due > now:
            try:
                await self._clock.sleep(due - now)
                self.check()
            except BaseException:
                self._slots.remove(due)  # not sent
                raise

    def limited(self, headers: Mapping[str, str] | None) -> RateLimited:
        """Tidal answered with a rate limit: note its end and return the error to raise."""
        now = self._clock.now()
        if seconds := _retry_after(headers, now):
            self._until = max(self._until, now + seconds)
        elif self._until <= now:  # else the answer to a request sent before the pause began
            self._until = now + self._pause
            self._pause = min(self._pause * 2, PAUSE_MAX)
        logger.warning("Tidal limits the requests for %d seconds.", self._until - now)
        return RateLimited(
            "Tidal limits the requests at the moment.", datetime.fromtimestamp(self._until, UTC)
        )

    def answered(self) -> None:
        """Tidal answered without a rate limit, so the next pause is a short one again."""
        if self._until <= self._clock.now():
            self._pause = PAUSE_SECONDS


def _retry_after(headers: Mapping[str, str] | None, now: float) -> float | None:
    """The header holds seconds or a date."""
    text = (headers or {}).get("Retry-After", "").strip()
    try:
        seconds = float(text) if text.isdecimal() else parsedate_to_datetime(text).timestamp() - now
    except (ValueError, OverflowError):
        return None
    return seconds if 0 < seconds <= NAMED_MAX else None
