"""Fixtures: the service on temporary volumes with the fake provider."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from anthology_source_streamrip.adapter.fake import FakeAdapter
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings


@pytest.fixture(autouse=True)
def no_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The developer's environment does not reach the tests."""
    for field in Settings.model_fields:
        monkeypatch.delenv(f"ANTHOLOGY_SOURCE_{field.upper()}", raising=False)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    imports, state = tmp_path / "imports", tmp_path / "state"
    imports.mkdir()
    state.mkdir()
    return Settings(imports_dir=imports, state_dir=state)


@pytest.fixture
def adapter() -> FakeAdapter:
    return FakeAdapter(logged_in=True)


@pytest.fixture
def client(settings: Settings, adapter: FakeAdapter) -> TestClient:
    return TestClient(create_app(settings, adapter), raise_server_exceptions=False)
