"""Threads per project and where follow-ups go (FR-GML-06, FR-GML-07, FR-GML-08)."""

from __future__ import annotations

import sqlite3

import pytest

from tools.data import (
    add_thread,
    followup_thread,
    get_mailbox,
    last_sent_thread,
    latest_reply_thread,
    list_threads,
    record_seen,
    set_mailbox,
    unlink_thread,
    unlinked_threads,
)


def _sent_email(conn, pid, thread, sent_at, version):
    conn.execute(
        "INSERT INTO email (project_id, kind, version, subject, body, status, conversation_id, "
        "created_at, sent_at) VALUES (?, 'outreach', ?, 'S', 'B', 'sent', ?, 'now', ?)",
        (pid, version, thread, sent_at),
    )
    conn.commit()


def test_threads_linked_in_order__FR_GML_07(conn, project_id):
    add_thread(conn, project_id, "100", "sent")
    add_thread(conn, project_id, "200", "linked")
    add_thread(conn, project_id, "200", "linked")  # again: no duplicate
    assert list_threads(conn, project_id) == ["100", "200"]


def test_not_related_stays_unlinked__FR_GML_07(conn, project_id):
    add_thread(conn, project_id, "100", "sent")
    add_thread(conn, project_id, "200", "linked")
    unlink_thread(conn, project_id, "200")
    add_thread(conn, project_id, "200", "linked")  # found again later: stays unlinked
    assert list_threads(conn, project_id) == ["100"]
    assert unlinked_threads(conn, project_id) == ["200"]


def test_unlink_unknown_thread_is_remembered(conn, project_id):
    unlink_thread(conn, project_id, "300")
    assert unlinked_threads(conn, project_id) == ["300"]


def test_bad_thread_source(conn, project_id):
    with pytest.raises(ValueError):
        add_thread(conn, project_id, "1", "guessed")


def test_record_seen_once__FR_GML_06(conn, project_id):
    assert record_seen(conn, "<m1@acme.com>", project_id, "100", "2026-12-16T01:00:00+00:00")
    assert not record_seen(conn, "<m1@acme.com>", project_id, "100", "2026-12-16T01:00:00+00:00")


def test_follow_up_goes_to_latest_reply_thread__FR_GML_08(conn, project_id):
    """They reply in a new thread, then back in the original: the answer follows them."""
    add_thread(conn, project_id, "100", "sent")
    _sent_email(conn, project_id, "100", "2026-12-16T01:00:00+00:00", 1)
    add_thread(conn, project_id, "200", "linked")
    record_seen(conn, "<a>", project_id, "200", "2026-12-16T02:00:00+00:00")
    assert followup_thread(conn, project_id, "answer") == "200"
    record_seen(conn, "<b>", project_id, "100", "2026-12-16T03:00:00+00:00")
    assert followup_thread(conn, project_id, "answer") == "100"
    assert followup_thread(conn, project_id, "thank_you") == "100"


def test_reminder_goes_to_last_sent_thread__FR_GML_08(conn, project_id):
    add_thread(conn, project_id, "100", "sent")
    _sent_email(conn, project_id, "100", "2026-12-16T01:00:00+00:00", 1)
    add_thread(conn, project_id, "200", "linked")
    record_seen(conn, "<a>", project_id, "200", "2026-12-16T02:00:00+00:00")
    assert followup_thread(conn, project_id, "reminder") == "100"
    _sent_email(conn, project_id, "200", "2026-12-16T04:00:00+00:00", 2)
    assert last_sent_thread(conn, project_id) == "200"
    assert followup_thread(conn, project_id, "reminder") == "200"


def test_reply_in_unlinked_thread_not_used__FR_GML_08(conn, project_id):
    add_thread(conn, project_id, "100", "sent")
    add_thread(conn, project_id, "200", "linked")
    record_seen(conn, "<a>", project_id, "200", "2026-12-16T02:00:00+00:00")
    unlink_thread(conn, project_id, "200")
    assert latest_reply_thread(conn, project_id) is None
    assert followup_thread(conn, project_id, "answer") == "100"


def test_followup_thread_none_without_threads(conn, project_id):
    assert followup_thread(conn, project_id, "answer") is None
    with pytest.raises(ValueError):
        followup_thread(conn, project_id, "outreach")


def test_mailbox_state__FR_GML_03(conn):
    assert get_mailbox(conn) is None
    m = set_mailbox(conn, "gmail", "bot@gmail.com", "connected")
    assert (m.address, m.state, m.notified) == ("bot@gmail.com", "connected", False)
    m = set_mailbox(conn, "gmail", "bot@gmail.com", "rejected", notified=True)
    assert (m.state, m.notified) == ("rejected", True)
    assert conn.execute("SELECT COUNT(*) FROM mailbox").fetchone()[0] == 1


def test_mailbox_state_checked(conn):
    with pytest.raises(sqlite3.IntegrityError):
        set_mailbox(conn, "gmail", "bot@gmail.com", "maybe")
