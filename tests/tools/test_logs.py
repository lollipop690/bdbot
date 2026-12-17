"""send_log and usage_log are insert-only; sent emails cannot be edited (FR-ACC-03)."""

from __future__ import annotations

import sqlite3

import pytest

from tools.data import log_send, log_usage

OWNER = 111


@pytest.fixture
def email_id(conn, project_id) -> int:
    cur = conn.execute(
        "INSERT INTO email (project_id, kind, version, subject, body, created_at) "
        "VALUES (?, 'outreach', 1, 'Hello', 'Body', 'now')",
        (project_id,),
    )
    conn.commit()
    return cur.lastrowid


def test_log_send_inserts__FR_ACC_03(conn, project_id, email_id):
    row_id = log_send(conn, email_id, project_id, OWNER, ["a@x.com"], [], "Hello")
    row = conn.execute("SELECT * FROM send_log WHERE id = ?", (row_id,)).fetchone()
    assert (row["sent_by"], row["to_json"], row["subject"]) == (OWNER, '["a@x.com"]', "Hello")
    assert row["sent_at"]


@pytest.mark.parametrize(
    "sql", ["UPDATE send_log SET subject = 'x'", "DELETE FROM send_log"]
)
def test_send_log_insert_only__FR_ACC_03(conn, project_id, email_id, sql):
    log_send(conn, email_id, project_id, OWNER, ["a@x.com"], [], "Hello")
    with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
        conn.execute(sql)
    assert conn.execute("SELECT subject FROM send_log").fetchone()[0] == "Hello"


def test_log_usage_inserts(conn, project_id):
    row_id = log_usage(
        conn, agent="researcher", provider="claude", model="claude-haiku-5-5",
        input_tokens=10, output_tokens=5, project_id=project_id, cost_usd=0.01, duration_ms=900,
    )
    row = conn.execute("SELECT * FROM usage_log WHERE id = ?", (row_id,)).fetchone()
    assert (row["agent"], row["provider"], row["model"]) == (
        "researcher", "claude", "claude-haiku-5-5"
    )


def test_log_usage_keeps_the_stage__NFR_MAINT_01(conn, project_id):
    row_id = log_usage(
        conn, agent="matcher", provider="claude", model="m", input_tokens=1,
        output_tokens=1, project_id=project_id, duration_ms=5, stage="match",
    )
    row = conn.execute("SELECT stage, duration_ms FROM usage_log WHERE id = ?", (row_id,)).fetchone()
    assert (row["stage"], row["duration_ms"]) == ("match", 5)


def test_log_usage_without_project(conn):
    assert log_usage(conn, agent="prospector", provider="claude", model="m",
                     input_tokens=1, output_tokens=1)


@pytest.mark.parametrize(
    "sql", ["UPDATE usage_log SET input_tokens = 0", "DELETE FROM usage_log"]
)
def test_usage_log_insert_only(conn, sql):
    log_usage(conn, agent="a", provider="claude", model="m", input_tokens=1, output_tokens=1)
    with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
        conn.execute(sql)


def test_send_log_needs_real_email(conn, project_id):
    with pytest.raises(sqlite3.IntegrityError):
        log_send(conn, 999, project_id, OWNER, ["a@x.com"], [], "Hello")


def test_sent_email_cannot_be_edited(conn, email_id):
    conn.execute("UPDATE email SET status = 'sent', sent_at = 'now' WHERE id = ?", (email_id,))
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError, match="cannot be edited"):
        conn.execute("UPDATE email SET body = 'changed' WHERE id = ?", (email_id,))
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute("DELETE FROM email WHERE id = ?", (email_id,))


def test_draft_email_can_be_edited(conn, email_id):
    conn.execute("UPDATE email SET body = 'v1 fix' WHERE id = ?", (email_id,))
    assert conn.execute("SELECT body FROM email").fetchone()[0] == "v1 fix"


def test_log_send_keeps_cc__FR_ACC_03(conn, project_id, email_id):
    row_id = log_send(conn, email_id, project_id, OWNER, ["a@x.com"], ["b@x.com"], "Hello")
    row = conn.execute("SELECT cc_json FROM send_log WHERE id = ?", (row_id,)).fetchone()
    assert row[0] == '["b@x.com"]'


def test_email_version_unique(conn, project_id, email_id):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO email (project_id, kind, version, subject, body, created_at) "
            "VALUES (?, 'outreach', 1, 'Again', 'Body', 'now')",
            (project_id,),
        )


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        (None, True),
        ("https://www.linkedin.com/in/someone", True),
        ("https://www.linkedin.com/company/acme", False),
        ("https://example.com/in/x", False),
    ],
)
def test_contact_linkedin_profile_links_only__NFR_COMP_01(conn, project_id, url, ok):
    sql = (
        "INSERT INTO contact (project_id, name, linkedin_url, source_url, created_at) "
        "VALUES (?, 'A', ?, 'https://acme.com/team', 'now')"
    )
    if ok:
        conn.execute(sql, (project_id, url))
    else:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql, (project_id, url))
