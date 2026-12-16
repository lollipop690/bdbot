"""Data helpers for the stage flow: cancel/reopen, portfolios, recipients, contacts,
emails and sends, status log, shown companies."""

from __future__ import annotations

import sqlite3

import pytest

from tools import data


def test_cancel_and_reopen__FR_NAV_04__FR_NAV_05(conn, project_id):
    data.set_stage(conn, project_id, "match")
    p = data.cancel_project(conn, project_id)
    assert (p.stage, p.cancelled_at_stage) == ("cancelled", "match")
    p = data.cancel_project(conn, project_id)  # twice keeps the saved stage
    assert p.cancelled_at_stage == "match"
    p = data.reopen_project(conn, project_id)
    assert (p.stage, p.cancelled_at_stage) == ("match", None)


def test_portfolios_checked__FR_MAT_03(conn, project_id):
    p = data.set_portfolios(conn, project_id, ["Hackathons", "Podcast", "Hackathons"])
    assert p.portfolios == ["Hackathons", "Podcast"]
    assert data.set_portfolios(conn, project_id, []).portfolios == []
    with pytest.raises(ValueError):
        data.set_portfolios(conn, project_id, ["Sponsorship"])


@pytest.mark.parametrize("good", ["a@b.co", "jane.tan+bd@acme.com.sg"])
def test_email_format_ok__FR_CON_02(good):
    assert data.is_email(good)


@pytest.mark.parametrize("bad", ["", "jane", "jane@", "@acme.com", "a b@c.com", "a@b", "a@b,c.com"])
def test_email_format_bad__FR_CON_02(bad):
    assert not data.is_email(bad)


def test_set_recipients__FR_CON_02(conn, project_id):
    p = data.set_recipients(conn, project_id, ["a@acme.com"], ["b@acme.com", "A@acme.com"])
    assert (p.to, p.cc) == (["a@acme.com"], ["b@acme.com"])  # To is not repeated in CC
    with pytest.raises(ValueError):
        data.set_recipients(conn, project_id, ["not-an-address"], [])
    assert data.get_project(conn, project_id).to == ["a@acme.com"]


def test_split_addresses():
    assert data.split_addresses(" a@b.co, c@d.co;e@f.co  ") == ["a@b.co", "c@d.co", "e@f.co"]


def test_contacts_public_only__FR_CON_05__FR_CON_06(conn, project_id):
    c = data.add_contact(
        conn,
        project_id,
        "Jamie Tan",
        "Head of Partnerships",
        "not an email",
        "https://www.linkedin.com/company/acme",
        "https://acme.com/team",
    )
    assert c.email is None and c.linkedin_url is None
    again = data.add_contact(
        conn, project_id, "Jamie Tan", "Head", None, None, "https://acme.com/team"
    )
    assert again.id == c.id  # saved once
    d = data.add_contact(
        conn,
        project_id,
        "Sam Lee",
        "CTO",
        "sam@acme.com",
        "https://sg.linkedin.com/in/sam-lee",
        "https://acme.com/about",
    )
    assert d.linkedin_url == "https://sg.linkedin.com/in/sam-lee"
    assert [x.name for x in data.list_contacts(conn, project_id)] == ["Jamie Tan", "Sam Lee"]
    with pytest.raises(ValueError):
        data.add_contact(conn, project_id, "No Source", None, None, None, " ")


def test_email_versions_and_discard__FR_EML_04(conn, project_id):
    v1 = data.create_email(conn, project_id, "outreach", "S", "B1", {"brief": 1})
    v2 = data.create_email(conn, project_id, "outreach", "S", "B2", {"brief": 1})
    assert (v1.version, v2.version, v2.based_on) == (1, 2, {"brief": 1})
    assert data.latest_email(conn, project_id, "outreach").id == v2.id
    assert data.discard_email(conn, v2.id).status == "discarded"
    assert data.latest_email(conn, project_id, "outreach", "draft").id == v1.id
    with pytest.raises(ValueError):
        data.create_email(conn, project_id, "newsletter", "S", "B")


def test_record_sent__FR_ACC_03__FR_TRK_03(conn, project_id):
    data.set_stage(conn, project_id, "email")
    e = data.create_email(conn, project_id, "outreach", "Hello", "Body")
    assert not data.outreach_sent(conn, project_id)
    sent = data.record_sent(
        conn, e.id, 111, "Keane", ["a@acme.com"], ["b@acme.com"], "<m1@x>", "T1", "pitch"
    )
    assert (sent.status, sent.to, sent.cc, sent.conversation_id) == (
        "sent",
        ["a@acme.com"],
        ["b@acme.com"],
        "T1",
    )
    p = data.get_project(conn, project_id)
    assert (p.stage, p.thread_state, p.conversation_id, p.reminder_count) == (
        "pitch",
        "awaiting_reply",
        "T1",
        0,
    )
    assert p.last_email_at is not None
    assert data.outreach_sent(conn, project_id)
    assert data.list_threads(conn, project_id) == ["T1"]
    rec = data.last_send(conn, project_id)
    assert (rec.sent_by_name, rec.to, rec.subject) == ("Keane", ["a@acme.com"], "Hello")
    with pytest.raises(LookupError):  # sent once only
        data.record_sent(conn, e.id, 111, "Keane", ["a@acme.com"], [], "<m2@x>", "T1")
    with pytest.raises(sqlite3.IntegrityError):  # sent emails cannot change
        conn.execute("UPDATE email SET body = 'x' WHERE id = ?", (e.id,))


def test_reminder_adds_to_count__FR_FUP_02(conn, project_id):
    e = data.create_email(conn, project_id, "reminder", "Re: Hello", "Body")
    data.record_sent(conn, e.id, 111, "Keane", ["a@acme.com"], [], "<r1@x>", None)
    p = data.get_project(conn, project_id)
    assert p.reminder_count == 1 and p.conversation_id is None


def test_thread_message_ids__FR_GML_08(conn, project_id):
    e = data.create_email(conn, project_id, "outreach", "Hello", "Body")
    data.record_sent(conn, e.id, 111, "Keane", ["a@acme.com"], [], "<m1@x>", "T1")
    data.record_seen(conn, "<r1@acme>", project_id, "T1", "2999-01-01T00:00:00+00:00")
    ids = data.thread_message_ids(conn, project_id, "T1")
    assert [(m, company) for m, _, company in ids] == [("<m1@x>", False), ("<r1@acme>", True)]
    assert data.thread_message_ids(conn, project_id, None) == []


def test_status_logged__FR_STS_01__NFR_SEC_04(conn, project_id):
    p = data.set_status(conn, project_id, "meeting_set", 111, "Keane")
    assert p.status == "meeting_set" and p.thread_state == "none"
    data.set_status(conn, project_id, "meeting_done", 111, "Keane")
    log = data.status_history(conn, project_id)
    assert [(r["old_status"], r["new_status"], r["changed_by"]) for r in log] == [
        ("none", "meeting_set", 111),
        ("meeting_set", "meeting_done", 111),
    ]
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE status_log SET new_status = 'declined'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM status_log")
    with pytest.raises(ValueError):
        data.set_status(conn, project_id, "none", 111, "Keane")


def test_shown_companies__FR_FIND_04(conn, project_id):
    data.add_shown(conn, project_id, ["Acme Pte Ltd", "acme", "Beta Labs"])
    assert data.shown_keys(conn, project_id) == {"acme", "beta labs"}


def test_chat_state_pending(conn):
    data.set_chat_state(conn, 5, None, "x", {"company": "Acme"})
    assert data.get_chat_state(conn, 5).pending == {"company": "Acme"}
    data.set_chat_state(conn, 5, None, None)
    assert data.get_chat_state(conn, 5).pending == {}
