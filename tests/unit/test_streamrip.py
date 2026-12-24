"""streamrip works with the newer versions that pyproject.toml forces on it."""

from importlib.metadata import version
from pathlib import Path

import pytest


def test_the_used_parts_can_be_imported(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # streamrip creates its configuration folder when it is imported.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from streamrip.client.tidal import TidalClient
    from streamrip.metadata.tagger import tag_file

    assert version("streamrip") == "2.1.0"
    # Internal functions the adapter relies on.
    for name in ("_api_post", "_api_request", "get_metadata", "search"):
        assert callable(getattr(TidalClient, name))
    assert callable(tag_file)
