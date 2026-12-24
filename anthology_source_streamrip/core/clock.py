"""The time, replaceable in tests."""

import asyncio
import time


class Clock:
    def now(self) -> float:
        """Seconds since 1970."""
        return time.time()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
