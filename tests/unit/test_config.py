"""Settings and start of the service."""

import logging

import pytest
import uvicorn

from anthology_source_streamrip.__main__ import main
from anthology_source_streamrip.core.config import Settings


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """The calls of uvicorn, which is not started."""
    calls: list[dict] = []
    monkeypatch.setattr(uvicorn, "run", lambda _, **options: calls.append(options))
    return calls


@pytest.mark.scenario("service > Configuration > Defaults")
def test_defaults(started: list[dict]) -> None:
    assert main([]) == 0

    assert started[0]["port"] == 8420
    settings = Settings()
    assert settings.requests_per_minute == 60
    assert settings.parallel_downloads == 1
    assert settings.log_level == "info"


def test_values_from_the_environment(monkeypatch: pytest.MonkeyPatch, started: list[dict]) -> None:
    monkeypatch.setenv("ANTHOLOGY_SOURCE_PORT", "8425")
    monkeypatch.setenv("ANTHOLOGY_SOURCE_LOG_LEVEL", "debug")

    assert main(["--fake"]) == 0

    assert (started[0]["port"], started[0]["log_level"]) == (8425, "debug")


@pytest.mark.scenario("service > Configuration > Value out of range")
@pytest.mark.parametrize(
    ("name", "value", "allowed"),
    [
        ("ANTHOLOGY_SOURCE_PARALLEL_DOWNLOADS", "10", "1 to 4"),
        ("ANTHOLOGY_SOURCE_REQUESTS_PER_MINUTE", "0", "1 to 60"),
        ("ANTHOLOGY_SOURCE_LOG_LEVEL", "loud", "debug, info, warning or error"),
    ],
)
def test_refused_values_stop_the_start(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    started: list[dict],
    name: str,
    value: str,
    allowed: str,
) -> None:
    monkeypatch.setenv(name, value)

    with caplog.at_level(logging.ERROR):
        assert main([]) != 0

    assert started == []
    assert name in caplog.text
    assert allowed in caplog.text
