"""Problems with the volumes in the health and in the log."""

import logging
import os

import pytest
from fastapi.testclient import TestClient

from anthology_source_streamrip.adapter.fake import FakeAdapter
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings


def check(settings: Settings, caplog: pytest.LogCaptureFixture, expected: str) -> None:
    with caplog.at_level(logging.ERROR):
        client = TestClient(create_app(settings, FakeAdapter()))
    health = client.get("/v1/health").json()

    assert health["ok"] is False
    assert expected in health["message"]
    assert expected in caplog.text
    assert client.get("/v1/info").status_code == 200


@pytest.mark.scenario("service > Container > Imports volume not writable")
def test_missing_imports_volume(settings: Settings, caplog: pytest.LogCaptureFixture) -> None:
    settings.imports_dir.rmdir()

    check(settings, caplog, "The imports volume is missing")


@pytest.mark.scenario("service > Container > Imports volume not writable")
@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_read_only_imports_volume(settings: Settings, caplog: pytest.LogCaptureFixture) -> None:
    settings.imports_dir.chmod(0o555)

    check(settings, caplog, "The imports volume is not writable")


def test_missing_state_volume(settings: Settings, caplog: pytest.LogCaptureFixture) -> None:
    settings.state_dir.rmdir()

    check(settings, caplog, "The state volume is missing")


def test_repaired_volume(settings: Settings) -> None:
    settings.imports_dir.rmdir()
    client = TestClient(create_app(settings, FakeAdapter()))
    settings.imports_dir.mkdir()

    assert client.get("/v1/health").json()["ok"] is True
