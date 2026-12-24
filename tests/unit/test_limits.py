"""The budget of requests and the pauses that Tidal asks for (spec: service, Rate limits)."""

import asyncio
from datetime import UTC, datetime
from email.utils import format_datetime

import pytest

from anthology_source_streamrip.adapter.limits import Limits
from anthology_source_streamrip.core.errors import RateLimited
from tests.tidal import START, FakeClock

FOREVER = float("inf")


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def left(limits: Limits, clock: FakeClock) -> float:
    return limits.until.timestamp() - clock.now() if limits.until else 0


@pytest.mark.scenario("service > Rate limits > Request budget used up")
async def test_budget(clock: FakeClock) -> None:
    limits = Limits(clock, 60)
    sent: list[float] = []

    async def request() -> None:
        await limits.slot(FOREVER)
        sent.append(clock.now())

    await clock.advance(30)
    requests = [asyncio.create_task(request()) for _ in range(90)]
    await clock.advance(30)
    requests += [asyncio.create_task(request()) for _ in range(60)]
    await clock.advance(200)
    await asyncio.gather(*requests)

    assert len(sent) == 150
    for start in sent:
        assert sum(start <= time < start + 60 for time in sent) <= 60
    assert max(sent) == START + 30 + 120


async def test_impatient_request_is_refused(clock: FakeClock) -> None:
    limits = Limits(clock, 1)
    await limits.slot(0)

    with pytest.raises(RateLimited) as refused:
        await limits.slot(5)

    assert refused.value.until.timestamp() == START + 60
    assert limits.until is None  # Tidal has not limited anything


async def test_cancelled_request_gives_its_slot_back(clock: FakeClock) -> None:
    limits = Limits(clock, 1)
    await limits.slot(0)
    waiting = asyncio.create_task(limits.slot(FOREVER))
    await clock.settle()
    waiting.cancel()
    await asyncio.wait([waiting])

    next_one = asyncio.create_task(limits.slot(FOREVER))
    await clock.advance(60)

    await next_one


async def test_waiting_request_notices_a_limit(clock: FakeClock) -> None:
    limits = Limits(clock, 1)
    await limits.slot(0)
    waiting = asyncio.create_task(limits.slot(FOREVER))
    await clock.settle()
    limits.limited({"Retry-After": "300"})

    await clock.advance(60)

    with pytest.raises(RateLimited):
        await waiting


@pytest.mark.scenario("service > Rate limits > Provider names no time")
async def test_pauses_double(clock: FakeClock) -> None:
    limits = Limits(clock, 60)
    pauses = []
    for _ in range(6):
        limits.limited({})
        pauses.append(left(limits, clock))
        await clock.advance(pauses[-1])
        assert limits.until is None

    assert pauses == [60, 120, 240, 480, 900, 900]

    limits.answered()
    limits.limited(None)
    assert left(limits, clock) == 60


async def test_answers_to_requests_sent_together_count_once(clock: FakeClock) -> None:
    limits = Limits(clock, 60)
    limits.limited({})
    await clock.advance(1)
    limits.limited({})
    limits.answered()  # sent before the limit as well

    assert left(limits, clock) == 59
    await clock.advance(59)
    limits.limited({})
    assert left(limits, clock) == 120


@pytest.mark.parametrize(
    ("header", "seconds"),
    [
        ("90", 90),
        (format_datetime(datetime.fromtimestamp(START + 45, UTC), usegmt=True), 45),
        ("0", 60),
        ("-5", 60),
        ("soon", 60),
        ("9" * 400, 60),
        (format_datetime(datetime.fromtimestamp(START - 45, UTC), usegmt=True), 60),
    ],
)
async def test_named_time(clock: FakeClock, header: str, seconds: int) -> None:
    limits = Limits(clock, 60)

    limits.limited({"Retry-After": header})

    assert left(limits, clock) == seconds
