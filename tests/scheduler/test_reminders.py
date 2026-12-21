"""The daily reminder job (FR-FUP-01, FR-FUP-02) and the job schedule."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from freezegun import freeze_time
from telegram.error import NetworkError

from agents.base import AgentError
from scheduler.jobs import add_jobs
from tools import data
from tools.mail import MailUnavailable

START = datetime(2026, 12, 21, 2, 0, tzinfo=UTC)


@pytest.fixture
def clock():
    with freeze_time(START, ignore=["asyncio"]) as frozen:
        yield frozen


async def test_reminder_after_7_days__FR_FUP_01(jobs, bot, mail, clock):
    p = await bot.to_sent()
    clock.move_to(START + timedelta(days=6, hours=23))
    assert await jobs.remind() == []
    clock.move_to(START + timedelta(days=7))
    [m] = await jobs.remind()
    assert 'No reply for "P" (Acme Robotics) since your last email on 21 Dec 2026' in m.text
    assert "reminder 1 of 2" in m.text
    assert list(m.buttons) == ["Approve & Send", "Refine", "Skip"]
    assert len(mail.sent) == 1  # nothing sent by itself (FR-EML-06)
    assert await jobs.remind() == []
    await jobs.press(m, "Approve & Send")
    assert len(mail.sent) == 2 and bot.project(p.id).reminder_count == 1


async def test_at_most_2_reminders__FR_FUP_02(jobs, bot, mail, clock):
    await bot.to_sent()
    for n in (1, 2):
        clock.tick(timedelta(days=7))
        [m] = await jobs.remind()
        assert f"reminder {n} of 2" in m.text
        await jobs.press(m, "Approve & Send")
    clock.tick(timedelta(days=30))
    assert await jobs.remind() == []


async def test_skip_is_not_asked_again__FR_FUP_06(jobs, bot, mail, clock):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    [m] = await jobs.remind()
    await jobs.press(m, "Skip")
    assert bot.labels() == ["Re-draft", "No, back to menu"]
    clock.tick(timedelta(days=1))
    assert await jobs.remind() == []
    await bot.press("Re-draft")
    assert "Approve & Send" in bot.labels()


async def test_reply_found_first_means_no_reminder__FR_FUP_01(jobs, bot, mail, clock, agents):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    mail.receive()
    [m] = await jobs.remind()
    assert m.text.startswith("Reply 1") and "write_reminder" not in agents.calls


async def test_cancelled_project_gets_no_reminder(jobs, bot, mail, clock):
    await bot.to_sent()
    await bot.command("cancel")
    clock.tick(timedelta(days=8))
    assert await jobs.remind() == []


async def test_gmail_down_waits_an_hour(jobs, bot, mail, clock, agents):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    mail.check_fail = MailUnavailable("down")
    assert await jobs.remind() == []
    assert "write_reminder" not in agents.calls
    again = jobs.queue.run_once.call_args.kwargs
    assert again["when"] == 3600 and again["job_kwargs"]["misfire_grace_time"] is None


async def test_paused_mailbox_makes_no_reminder__FR_GML_04(jobs, bot, mail, clock, agents):
    await bot.to_sent()
    data.set_mailbox(bot.conn, "gmail", "bot@gmail.com", "disconnected")
    clock.tick(timedelta(days=8))
    assert await jobs.remind() == [] and "write_reminder" not in agents.calls


async def test_ai_error_is_shown_and_tried_next_day__NFR_INT_02(
    jobs, bot, mail, clock, monkeypatch
):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    real = bot.agents.write_reminder

    async def broken(*a, **k):
        raise AgentError("writer", "the AI service is busy")

    monkeypatch.setattr(bot.agents, "write_reminder", broken, raising=False)
    [m] = await jobs.remind()
    assert "the AI service is busy" in m.text and "Send follow-up" in m.buttons
    assert await jobs.remind() == []  # a restart does not call the AI or message again
    clock.tick(timedelta(days=1))
    monkeypatch.setattr(bot.agents, "write_reminder", real, raising=False)
    [m] = await jobs.remind()
    assert "reminder 1 of 2" in m.text


async def test_unseen_draft_is_shown_later_without_a_second_ai_call(jobs, bot, mail, clock, agents):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    jobs.telegram.send_message.side_effect = NetworkError("down")
    await jobs.remind()
    jobs.telegram.send_message.side_effect = None
    [m] = await jobs.remind()
    assert "reminder 1 of 2" in m.text and agents.calls.count("write_reminder") == 1


async def test_open_project_and_typed_text_are_not_disturbed(jobs, bot, mail, clock):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    await bot.press_data("menu", "new")  # the owner is about to type a project name
    await jobs.remind()
    await bot.type("Brand new")
    assert bot.project().name == "Brand new"


async def test_refined_reminder_is_not_shown_again(jobs, bot, mail, clock):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    [m] = await jobs.remind()
    await jobs.press(m, "Refine")
    await bot.type("shorter")
    clock.tick(timedelta(days=1))
    assert await jobs.remind() == []


def test_schedule__FR_TRK_01__FR_FUP_01(cfg):
    queue = MagicMock()
    add_jobs(queue, cfg)
    assert queue.run_repeating.call_args.kwargs["interval"] == 900
    when = queue.run_daily.call_args.kwargs["time"]
    assert (when.hour, when.utcoffset()) == (9, timedelta(hours=8))
    queue.run_once.assert_called_once()
    for add in (queue.run_repeating, queue.run_daily, queue.run_once):  # late is not skipped
        assert add.call_args.kwargs["job_kwargs"]["misfire_grace_time"] is None


async def test_old_reminder_is_not_sent_after_a_reply__FR_FUP_01(jobs, bot, mail, clock):
    await bot.to_sent()
    clock.tick(timedelta(days=8))
    [reminder] = await jobs.remind()
    clock.tick(timedelta(hours=1))
    mail.receive()
    await jobs.check()
    await jobs.press(reminder, "Approve & Send")
    assert "they replied" in bot.text and len(mail.sent) == 1
    await bot.press("Answer their query")
    assert "Approve & Send" in bot.labels()
