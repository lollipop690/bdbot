"""Approve & Send problems, follow-ups and /update_status.

FR-ACC-04 / FR-GML-01 (blocked until connected), FR-GML-04, FR-GML-05, FR-GML-08,
NFR-INT-01, NFR-INT-03, FR-FUP-02 to 06, FR-TRK-03, FR-STS-01 to 03, NFR-SEC-04.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace

from orchestrator.screens import RECONNECT_NOTICE
from orchestrator.sending import (
    ASK_QUESTION,
    ASK_REASON,
    DISCARDED,
    LOGIN_REJECTED,
    MAX_REMINDERS_TEXT,
    MAYBE_SENT,
    NOT_CONNECTED,
    UNAVAILABLE,
)
from tools import data
from tools.mail import MailAuthError, MailMaybeSent, MailUnavailable


def _unsent(bot) -> bool:
    p = bot.project()
    draft = data.latest_email(bot.conn, p.id, "outreach")
    return p.stage == "email" and draft.status == "draft"


async def test_not_connected_keeps_draft__FR_ACC_04__NFR_INT_01(bot, mail):
    await bot.to_email_draft()
    data.set_mailbox(bot.conn, "gmail", "bot@gmail.com", "disconnected")
    await bot.press("Approve & Send")
    assert bot.text.startswith(NOT_CONNECTED)
    assert "Approve & Send" in bot.labels()  # press again after /setup
    assert mail.sent == [] and _unsent(bot)
    data.set_mailbox(bot.conn, "gmail", "bot@gmail.com", "connected")
    await bot.press("Approve & Send")
    assert len(mail.sent) == 1


async def test_test_mode_names_the_address__FR_GML_05(bot, mail):
    bot.cfg = replace(bot.cfg, gmail_test_recipients=("me2@gmail.com",))
    await bot.to_email_draft(to="jane@acme.com")
    await bot.press("Approve & Send")
    assert "not in GMAIL_TEST_RECIPIENTS: jane@acme.com" in bot.text
    assert mail.sent == [] and _unsent(bot)


async def test_login_rejected_sends_reconnect_once__FR_GML_04(bot, mail):
    await bot.to_email_draft()
    mail.fail = MailAuthError("bad password")
    await bot.press("Approve & Send")
    assert bot.screens[0].text.startswith(LOGIN_REJECTED)
    assert bot.screens[-1].text == RECONNECT_NOTICE
    assert bot.screens[-1].buttons[0][0].label == "Reconnect"
    assert data.get_mailbox(bot.conn).state == "rejected"
    assert _unsent(bot)
    await bot.press("Approve & Send")  # mail is paused now: no second notice
    assert bot.text.startswith(NOT_CONNECTED)


async def test_limit_or_outage_keeps_draft__NFR_INT_03(bot, mail):
    await bot.to_email_draft()
    mail.fail = MailUnavailable("421 try later")
    await bot.press("Approve & Send")
    assert bot.text.startswith(UNAVAILABLE) and _unsent(bot)


async def test_maybe_sent_says_check_sent_mail(bot, mail):
    await bot.to_email_draft()
    mail.fail = MailMaybeSent("broke")
    await bot.press("Approve & Send")
    assert bot.text.startswith(MAYBE_SENT) and _unsent(bot)


async def test_refused_addresses_named(bot, mail):
    mail.refused = ["jane@acme.com"]
    await bot.to_sent()
    assert "Gmail would not deliver to: jane@acme.com." in bot.text


async def test_follow_up_menu__FR_FUP_03(bot):
    p = await bot.to_sent()
    await bot.press_data("open", p.id)
    await bot.press("Send follow-up")
    assert bot.labels() == ["Reminder", "Thank you", "Answer a query"]


async def test_follow_up_before_send_refused(bot):
    p = await bot.to_research()
    await bot.press_data("fu", p.id)
    assert "after the outreach email is sent" in bot.text


async def test_reminder_in_thread_and_max_2__FR_FUP_02__FR_GML_08(bot, mail):
    p = await bot.to_sent()
    for n in (1, 2):
        await bot.press_data("fut", p.id, "reminder")
        assert bot.text.startswith("Follow-up draft: Reminder")
        assert "Subject: Re: " in bot.text
        await bot.press("Approve & Send")
        sent = mail.sent[-1]
        assert sent.in_reply_to == f"<m{n}@bot>"  # replies to the club's last email
        assert sent.references[0] == "<m1@bot>"
        assert sent.subject.startswith("Re: ")
    assert bot.project().reminder_count == 2
    await bot.press_data("fut", p.id, "reminder")
    assert bot.text == MAX_REMINDERS_TEXT
    assert len(mail.sent) == 3


async def test_answer_goes_to_latest_reply_thread__FR_FUP_05__FR_GML_08(bot, mail):
    p = await bot.to_sent()
    data.add_thread(bot.conn, p.id, "T2", "linked")
    data.record_seen(bot.conn, "<r1@acme>", p.id, "T1", "2026-12-01T00:00:00+00:00")
    data.record_seen(bot.conn, "<r2@acme>", p.id, "T2", "2026-12-02T00:00:00+00:00")
    await bot.press_data("fut", p.id, "answer")
    assert bot.text == ASK_QUESTION
    await bot.type("Can you do a workshop in March?")
    assert "Can you do a workshop in March?" in bot.text
    mail.thread_id = "T2"
    await bot.press("Approve & Send")
    sent = mail.sent[-1]
    assert sent.in_reply_to == "<r2@acme>" and sent.references == ["<r2@acme>"]
    answer = data.latest_email(bot.conn, p.id, "answer")
    assert answer.status == "sent" and answer.conversation_id == "T2"


async def test_thank_you_from_reason__FR_FUP_04(bot, mail):
    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "thank_you")
    assert bot.text == ASK_REASON
    await bot.type("for the meeting on Tuesday")
    assert "Thank you for the meeting on Tuesday" in bot.text
    await bot.press("Approve & Send")
    assert len(mail.sent) == 2


async def test_discard_then_redraft_or_menu__FR_FUP_06(bot, agents):
    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "answer")
    await bot.type("When is the event?")
    await bot.press("Discard")
    assert bot.text == DISCARDED
    assert bot.labels() == ["Re-draft", "No, back to menu"]
    assert data.latest_email(bot.conn, p.id, "answer").status == "discarded"
    await bot.press("Re-draft")
    assert "When is the event?" in bot.text  # same input
    assert data.latest_email(bot.conn, p.id, "answer").version == 2
    await bot.press("Discard")
    await bot.press("No, back to menu")
    assert bot.labels() == ["New outreach project", "Existing outreach project"]


async def test_refine_follow_up(bot):
    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "thank_you")
    await bot.type("for the call")
    await bot.press("Refine")
    await bot.type("warmer")
    assert "Follow-up draft: Thank you (version 2)" in bot.text
    assert "Sample revision for: warmer" in bot.text


async def test_answer_sets_awaiting_reply__FR_TRK_03(bot):
    p = await bot.to_sent()
    bot.conn.execute("UPDATE outreach_project SET thread_state = 'replied' WHERE id = ?", (p.id,))
    bot.conn.commit()
    await bot.press_data("fut", p.id, "answer")
    await bot.type("Q?")
    await bot.press("Approve & Send")
    assert bot.project().thread_state == "awaiting_reply"


async def test_update_status_lists_projects_when_none_open__FR_STS_02(bot, conn):
    data.create_project(conn, "Alpha", 111, "Keane")
    await bot.command("update_status")
    assert bot.text == "Which project's status do you want to set?"
    await bot.press("Alpha")
    assert bot.labels()[:4] == ["Meeting set", "Meeting done", "Partnered", "Declined"]


async def test_update_status_logged_and_kept__FR_STS_01__FR_STS_03__NFR_SEC_04(bot):
    p = await bot.to_sent()
    await bot.command("update_status")  # the open project
    assert f'Set the status of "{p.name}"' in bot.text
    await bot.press("Meeting set")
    assert bot.project().status == "meeting_set"
    log = data.status_history(bot.conn, p.id)
    assert [(r["new_status"], r["changed_by"]) for r in log] == [("meeting_set", 111)]
    await bot.press_data("fut", p.id, "reminder")
    await bot.press("Approve & Send")
    assert bot.project().status == "meeting_set"  # thread state never overwrites it


async def test_meeting_done_offers_thank_you__FR_FUP_04(bot):
    p = await bot.to_sent()
    await bot.press_data("st", p.id, "meeting_done")
    assert "Draft thank-you" in bot.labels()
    await bot.press("Draft thank-you")
    assert bot.text == ASK_REASON


async def test_no_status_button_on_open_project__FR_STS_01(bot):
    p = await bot.to_sent()
    await bot.press_data("open", p.id)
    assert not any("status" in lb.lower() for lb in bot.labels())


async def test_other_user_on_allowlist_logged_as_sender__FR_ACC_02(bot, mail):
    p = await bot.to_email_draft()
    bot.user_id = 222
    await bot.press_data("send", p.id, data.latest_email(bot.conn, p.id, "outreach").id)
    assert data.last_send(bot.conn, p.id).sent_by == 222


async def test_sent_but_not_saved_never_offers_send_again(bot, mail, monkeypatch):
    """Review fix: Gmail accepted it but saving failed -> say so, no Send button."""
    from orchestrator.sending import SENT_NOT_SAVED

    await bot.to_email_draft()

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(data, "record_sent", broken)
    await bot.press("Approve & Send")
    assert bot.text == SENT_NOT_SAVED and bot.labels() == []
    assert len(mail.sent) == 1


async def test_cancelled_project_sends_no_follow_up(bot, mail):
    """Review fix: Reopen first; old follow-up buttons are closed on a cancelled project."""
    from orchestrator.screens import CLOSED

    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "reminder")
    send = bot.find("Approve & Send")
    await bot.command("cancel")
    await bot.press_data(send.action, *send.args)
    assert bot.text == CLOSED
    await bot.press_data("open", p.id)
    assert bot.labels() == ["Reopen", "Documents"]
    assert len(mail.sent) == 1


async def test_recipients_changed_since_shown__FR_EML_03(bot, mail):
    from orchestrator.sending import RECIPIENTS_CHANGED

    p = await bot.to_email_draft()
    send = bot.find("Approve & Send")
    data.set_recipients(bot.conn, p.id, ["other@acme.com"], [])
    await bot.press_data(send.action, *send.args)
    assert bot.text.startswith(RECIPIENTS_CHANGED) and "To: other@acme.com" in bot.text
    assert mail.sent == []
    await bot.press("Approve & Send")  # the draft shown again, now with the new To
    assert mail.sent[0].to == ["other@acme.com"]


async def test_redraft_works_once(bot):
    from orchestrator.screens import CLOSED

    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "answer")
    await bot.type("When?")
    await bot.press("Discard")
    redraft = bot.find("Re-draft")
    await bot.press("Re-draft")
    await bot.press_data(redraft.action, *redraft.args)
    assert bot.text == CLOSED
    assert data.latest_email(bot.conn, p.id, "answer").version == 2


def test_status_never_overwritten_by_sends__FR_STS_03(conn):
    p = data.create_project(conn, "P", 111, "Keane")
    data.set_status(conn, p.id, "meeting_set", 111, "Keane")
    for kind in ("outreach", "answer"):
        e = data.create_email(conn, p.id, kind, "S", "B")
        data.record_sent(conn, e.id, 111, "Keane", ["a@acme.com"], [], f"<{kind}@x>", "T1")
        assert data.get_project(conn, p.id).status == "meeting_set"


async def test_sent_email_carries_the_signoff__FR_GML_09(bot, mail):
    await bot.to_sent()
    assert mail.sent[0].signoff is not None
    assert "sign-off file was not found" not in bot.text


async def test_missing_signoff_is_sent_plain_and_owner_told__FR_GML_09(bot, mail, monkeypatch):
    from orchestrator import sending

    monkeypatch.setattr(sending.signoff_tool, "load_signoff", lambda: None)
    await bot.to_sent()
    assert mail.sent[0].signoff is None
    assert sending.NO_SIGNOFF in bot.text


async def test_draft_says_the_signoff_is_added_on_send__FR_GML_09(bot):
    from orchestrator.screens import SIGNOFF_NOTE

    await bot.to_email_draft()
    assert SIGNOFF_NOTE in bot.text
