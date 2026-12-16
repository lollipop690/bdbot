"""Stage outputs are versioned and never overwritten (FR-EML-04, TR-08)."""

from __future__ import annotations

import sqlite3

import pytest

from tools.data import latest_output, output_versions, save_output


def test_save_twice_keeps_both_versions__FR_EML_04(conn, project_id):
    v1 = save_output(conn, project_id, "email_draft", {"body": "long"})
    v2 = save_output(conn, project_id, "email_draft", {"body": "shorter"})
    assert (v1.version, v2.version) == (1, 2)
    assert [o.content["body"] for o in output_versions(conn, project_id, "email_draft")] == [
        "long",
        "shorter",
    ]
    assert latest_output(conn, project_id, "email_draft").content == {"body": "shorter"}


def test_versions_count_per_kind_and_project(conn, project_id):
    save_output(conn, project_id, "profile", {"a": 1})
    assert save_output(conn, project_id, "ranking", [1]).version == 1
    conn.execute(
        "INSERT INTO outreach_project (name, owner_id, created_at, updated_at) "
        "VALUES ('Q', 111, 'now', 'now')"
    )
    other = conn.execute("SELECT MAX(id) FROM outreach_project").fetchone()[0]
    assert save_output(conn, other, "profile", {"b": 2}).version == 1


def test_latest_output_none_when_missing(conn, project_id):
    assert latest_output(conn, project_id, "deck") is None


def test_update_blocked_in_sql__TR_08(conn, project_id):
    save_output(conn, project_id, "brief", {"x": 1})
    with pytest.raises(sqlite3.IntegrityError, match="never overwritten"):
        conn.execute("UPDATE stage_output SET content = '{}'")
    assert latest_output(conn, project_id, "brief").content == {"x": 1}


def test_same_version_twice_rejected(conn, project_id):
    save_output(conn, project_id, "brief", {})
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO stage_output (project_id, kind, version, content, created_at) "
            "VALUES (?, 'brief', 1, '{}', 'now')",
            (project_id,),
        )


def test_unknown_kind_rejected(conn, project_id):
    with pytest.raises(ValueError):
        save_output(conn, project_id, "notes", {})


def test_unknown_project_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        save_output(conn, 9999, "profile", {})
