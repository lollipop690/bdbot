import os

import pytest

import config


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Files made by a test go to its own folder, never to the real data/."""
    folder = tmp_path / "data"
    monkeypatch.setattr(config, "DATA_DIR", folder)
    return folder


def pytest_collection_modifyitems(config, items):
    """Skip @pytest.mark.live tests unless BDBOT_LIVE=1 (Keane runs those)."""
    if os.environ.get("BDBOT_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set BDBOT_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
