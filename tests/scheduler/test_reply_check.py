"""The 15-minute reply check (FR-TRK-01 to 05, FR-GML-04, 06, 07, 08)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from freezegun import freeze_time
from telegram.error import BadRequest, NetworkError

from tests.orchestrator.conftest import OWNER_ID
from tools import data
from tools.mail import FoundReply, MailAuthError, MailError, MailUnavailable


async def test_reply_is_reported_once__FR_TRK_01__FR_TRK_02(jobs, bot, mail, agents):
    p = await bot.to_sent()
    calls = list(agents.calls)
    mail.receive("Yes, let us talk.\n\nOn Mon, 21 Dec 2026 at 09:00, MLDA wrote:\n> Hello Acme")
    [m] = await jobs.check()
    assert m.chat == OWNER_ID
    assert m.text.startswith('Reply 1 for "P" (Acme Robotics)\nIn the same thread')
    assert "jane@acme.com" in m.text and "Yes, let us talk." in m.text
    assert "Hello Acme" not in m.text
    assert list(m.buttons) == ["View reply", "Answer their query", "Open project"]
    assert await jobs.check() == []
    assert bot.project(p.id).thread_state == "replied"
    assert agents.calls == calls  # the check never calls an AI


async def test_nothing_sent_nothing_checked(jobs, bot, mail):
    await bot.to_email_draft()
    assert await jobs.check() == [] and mail.watches == []


async def test_answer_then_reply_2_with_no_end__FR_TRK_02__FR_TRK_03__FR_TRK_05(jobs, bot, mail):
    p = await bot.to_sent()
    for n in range(1, 5):
        mail.receive(f"Question {n}?")
        [m] = await jobs.check()
        assert m.text.startswith(f"Reply {n} for")
        await jobs.press(m, "Answer their query")
        assert f"Question {n}?" in bot.text  # the sample answer repeats the question
        await bot.press("Approve & Send")
        assert bot.project(p.id).thread_state == "awaiting_reply"
        assert mail.sent[-1].in_reply_to == mail.inbox[-1].message.message_id


async def test_view_reply_shows_everything_and_keeps_buttons__FR_TRK_02(jobs, bot, mail):
    await bot.to_sent()
    mail.receive("word " * 200 + "the end")
    [m] = await jobs.check()
    assert "the end" not in m.text and "…" in m.text
    await jobs.press(m, "View reply")
    assert "the end" in bot.text
    assert bot.labels() == ["View reply", "Answer their query", "Open project"]


async def test_cancelled_project_is_tracked_with_reopen__FR_TRK_04(jobs, bot, mail):
    p = await bot.to_sent()
    await bot.command("cancel")
    mail.receive()
    [m] = await jobs.check()
    assert "This project is cancelled" in m.text
    assert "Answer their query" not in m.buttons
    await jobs.press(m, "Reopen project")
    assert bot.project(p.id).stage == "pitch"


async def test_separate_email_and_not_related__FR_GML_07(jobs, bot, mail):
    p = await bot.to_sent()
    mail.receive("New topic", thread="T9", sender="tom@acme.com", subject="Hi", new_thread=True)
    [m] = await jobs.check()
    assert "Separate email (new thread)" in m.text and "Not related" in m.buttons
    assert data.list_threads(bot.conn, p.id) == ["T1", "T9"]
    await jobs.press(m, "Not related")
    assert "no longer tracked" in bot.text
    assert bot.project(p.id).thread_state == "awaiting_reply"
    mail.receive("More", thread="T9", sender="tom@acme.com", new_thread=True)
    assert await jobs.check() == []
    mail.receive("Real reply")
    [m] = await jobs.check()
    assert m.text.startswith("Reply 1 for")


async def test_answer_goes_into_their_new_thread__FR_GML_08(jobs, bot, mail):
    await bot.to_sent()
    mail.receive("Hello", thread="T9", sender="tom@acme.com", subject="About MLDA", new_thread=True)
    [m] = await jobs.check()
    mail.thread_id = "T9"
    await jobs.press(m, "Answer their query")
    await bot.press("Approve & Send")
    assert mail.sent[-1].subject == "Re: About MLDA"
    assert mail.sent[-1].in_reply_to == mail.inbox[-1].message.message_id


async def test_other_projects_thread_is_not_a_separate_email(jobs, bot, mail):
    """Two projects with one company: a reply belongs to the thread it is in."""
    first = await bot.to_sent()
    mail.thread_id = "T2"
    await bot.new_project("Second")
    await bot.press("I have a company")
    await bot.type("Acme Robotics")
    await bot.press("Proceed anyway")
    for label in ("Continue", "Approve", "Understand", "Change To"):
        await bot.press(label)
    await bot.type("jane@acme.com")
    await bot.press("Continue")
    await bot.press("Approve & Send")
    second = bot.project()
    mail.receive("For the first one", thread="T1", new_thread=True)
    [m] = await jobs.check()
    assert '"P"' in m.text and "In the same thread" in m.text
    assert bot.project(second.id).thread_state == "awaiting_reply"
    assert bot.project(first.id).thread_state == "replied"


async def test_status_is_never_changed__FR_STS_03(jobs, bot, mail):
    p = await bot.to_sent()
    data.set_status(bot.conn, p.id, "meeting_set", OWNER_ID, "Keane")
    mail.receive()
    await jobs.check()
    assert bot.project(p.id).status == "meeting_set"
    assert bot.project(p.id).thread_state == "replied"


async def test_notice_is_kept_when_telegram_is_down__FR_TRK_02(jobs, bot, mail):
    await bot.to_sent()
    mail.receive()
    jobs.telegram.send_message.side_effect = NetworkError("down")
    await jobs.check()
    jobs.telegram.send_message.side_effect = None
    [m] = await jobs.check()
    assert m.text.startswith("Reply 1") and await jobs.check() == []


async def test_rejected_login_pauses_with_one_reconnect__FR_GML_04(jobs, bot, mail):
    await bot.to_sent()
    mail.check_fail = MailAuthError("no")
    [m] = await jobs.check()
    assert "Reconnect" in m.buttons
    n = len(mail.watches)
    assert await jobs.check() == [] and len(mail.watches) == n


async def test_disconnected_mailbox_is_not_checked__FR_GML_03(jobs, bot, mail):
    await bot.to_sent()
    data.set_mailbox(bot.conn, "gmail", "bot@gmail.com", "disconnected")
    assert await jobs.check() == [] and mail.watches == []


@pytest.mark.parametrize("err", [MailUnavailable("down"), MailError("odd"), ValueError("bug")])
async def test_a_failed_check_is_quiet_and_tried_again(jobs, bot, mail, err):
    await bot.to_sent()
    mail.receive()
    mail.check_fail = err
    assert await jobs.check() == []
    mail.check_fail = None
    assert len(await jobs.check()) == 1


async def test_undelivered_email_is_not_a_reply(jobs, bot, mail):
    p = await bot.to_sent()
    mail.receive("Address not found: jane@acme.com", sender="mailer-daemon@googlemail.com")
    [m] = await jobs.check()
    assert "Delivery problem" in m.text and "Address not found" in m.text
    assert "Answer their query" not in m.buttons
    assert bot.project(p.id).thread_state == "awaiting_reply"
    mail.receive("Got it")
    assert (await jobs.check())[0].text.startswith("Reply 1")


async def test_thread_looked_up_later__FR_GML_06(jobs, bot, mail):
    mail.thread_id = None
    p = await bot.to_sent()
    mail.filed_later = "T5"
    mail.receive(thread="T5")
    assert len(await jobs.check()) == 1
    assert data.list_threads(bot.conn, p.id) == ["T5"]


async def test_senders_clock_does_not_matter__FR_TRK_03(jobs, bot, mail):
    p = await bot.to_sent()
    mail.receive(date=datetime.now(UTC) - timedelta(days=1))
    await jobs.check()
    assert bot.project(p.id).thread_state == "replied"


@pytest.mark.parametrize("date", [None, datetime(2099, 1, 1, tzinfo=UTC)])
async def test_message_without_id_is_reported_once(jobs, bot, mail, date):
    await bot.to_sent()
    with freeze_time(datetime.now(UTC), ignore=["asyncio"]) as clock:
        mail.receive()
        m = mail.inbox[0].message
        mail.inbox[0] = FoundReply(replace(m, message_id="", date=date), same_thread=True)
        assert len(await jobs.check()) == 1
        clock.tick(timedelta(minutes=15))
        assert await jobs.check() == []


async def test_one_refused_notice_does_not_block_the_others(jobs, bot, mail):
    await bot.to_sent()
    mail.receive("One")
    mail.receive("Two")
    jobs.telegram.send_message.side_effect = [BadRequest("no"), None]
    assert len(await jobs.check()) == 2
    jobs.telegram.send_message.side_effect = None
    [m] = await jobs.check()
    assert "One" in m.text


async def test_owner_who_left_the_allowlist_gets_nothing__FR_ACC_01(jobs, bot, mail):
    p = await bot.to_sent()
    data.ensure_user(bot.conn, 555, "Old member")
    bot.conn.execute("UPDATE outreach_project SET owner_id = 555 WHERE id = ?", (p.id,))
    bot.conn.commit()
    mail.receive()
    assert [m.chat for m in await jobs.check()] == [OWNER_ID]


async def test_follow_up_menu_offers_the_latest_reply__FR_FUP_05(jobs, bot, mail):
    p = await bot.to_sent()
    await bot.press_data("fut", p.id, "answer")
    assert bot.labels() == []
    mail.receive("What does it cost?")
    await jobs.check()
    await bot.press_data("fut", p.id, "answer")
    await bot.press("Answer their latest reply")
    assert "What does it cost?" in bot.text


async def test_long_reply_can_be_answered_and_redrafted__FR_FUP_05__FR_FUP_06(jobs, bot, mail):
    await bot.to_sent()
    mail.receive("Long question " * 400)
    [m] = await jobs.check()
    await jobs.press(m, "Answer their query")
    await bot.press("Discard")
    await bot.press("Re-draft")
    assert "Approve & Send" in bot.labels()


async def test_writer_gets_the_whole_conversation__FR_FUP_05(jobs, bot, mail, monkeypatch):
    p = await bot.to_sent()
    mail.receive("First?")
    [m] = await jobs.check()
    seen = {}
    real = bot.agents.write_answer

    async def spy(project_id, company, question, thread=None):
        seen["thread"] = thread
        return await real(project_id, company, question, thread)

    monkeypatch.setattr(bot.agents, "write_answer", spy, raising=False)
    await jobs.press(m, "Answer their query")
    assert [x["from"] for x in seen["thread"]] == ["club", "company"]
    assert bot.project(p.id).id == p.id


async def test_reply_without_text_asks_for_the_question(jobs, bot, mail):
    await bot.to_sent()
    mail.receive("")
    [m] = await jobs.check()
    assert "no text" in m.text
    await jobs.press(m, "Answer their query")
    assert "paste their question" in bot.text
    await bot.type("Can we meet?")
    assert "Approve & Send" in bot.labels()
