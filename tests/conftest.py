import os

import pytest


def pytest_collection_modifyitems(config, items):
    """Skip @pytest.mark.live tests unless BDBOT_LIVE=1 (Keane runs those)."""
    if os.environ.get("BDBOT_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set BDBOT_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
