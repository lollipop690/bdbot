from __future__ import annotations

import pytest

from storage.db import connect


@pytest.fixture
def conn(tmp_path):
    """A fresh database per test."""
    c = connect(tmp_path / "bdbot.db")
    yield c
    c.close()


@pytest.fixture
def project_id(conn) -> int:
    """One bare project, for tests that only need a project row."""
    conn.execute("INSERT INTO user VALUES (111, 'Keane', 'now')")
    cur = conn.execute(
        "INSERT INTO outreach_project (name, owner_id, created_at, updated_at) "
        "VALUES ('P', 111, 'now', 'now')"
    )
    conn.commit()
    return cur.lastrowid
