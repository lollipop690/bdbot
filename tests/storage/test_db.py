"""SQLite schema and migrations (TR-08)."""

from __future__ import annotations

import sqlite3

import pytest

from storage.db import connect, migrate, migration_files, schema_version

TABLES = {
    "user", "outreach_project", "duplicate_link", "stage_output", "contact", "email",
    "reply", "reminder_failure", "reminder_notice", "send_log", "usage_log", "seen_message", "shown_company", "chat_state", "schema_version",
    "project_thread", "mailbox",
}


def table_names(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {r[0] for r in rows}


def test_migrates_from_empty__TR_08(tmp_path):
    conn = connect(tmp_path / "sub" / "bdbot.db")
    assert TABLES <= table_names(conn)
    assert schema_version(conn) == migration_files()[-1][0]


def test_pragmas_on(tmp_path):
    conn = connect(tmp_path / "bdbot.db")
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_second_connect_applies_nothing_and_keeps_data(tmp_path):
    path = tmp_path / "bdbot.db"
    conn = connect(path)
    conn.execute("INSERT INTO user VALUES (1, 'K', 'now')")
    conn.commit()
    conn.close()
    conn = connect(path)
    assert conn.execute("SELECT COUNT(*) FROM user").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == len(
        migration_files()
    )


def test_new_migration_applied_in_order(tmp_path):
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "001_a.sql").write_text("CREATE TABLE a (x INTEGER);")
    conn = connect(tmp_path / "db.sqlite", folder)
    assert schema_version(conn) == 1
    (folder / "002_b.sql").write_text("CREATE TABLE b (x INTEGER);")
    assert migrate(conn, folder) == 2
    assert {"a", "b"} <= table_names(conn)


def test_failed_migration_rolls_back(tmp_path):
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "001_a.sql").write_text("CREATE TABLE a (x INTEGER);")
    conn = connect(tmp_path / "db.sqlite", folder)
    (folder / "002_bad.sql").write_text("CREATE TABLE b (x INTEGER); THIS IS NOT SQL;")
    with pytest.raises(sqlite3.Error):
        migrate(conn, folder)
    assert "b" not in table_names(conn)
    assert schema_version(conn) == 1


def test_bad_migration_name_rejected(tmp_path):
    (tmp_path / "init.sql").write_text("")
    with pytest.raises(ValueError):
        migration_files(tmp_path)


def test_foreign_key_enforced(tmp_path):
    conn = connect(tmp_path / "bdbot.db")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO outreach_project (name, owner_id, created_at, updated_at) "
            "VALUES ('x', 42, 'now', 'now')"
        )
