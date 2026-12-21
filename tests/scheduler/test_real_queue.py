"""The real job queue with a short interval: the jobs start and repeat (FR-TRK-01)."""

from __future__ import annotations

import asyncio
from dataclasses import replace

from scheduler import jobs as schedule
from tests.bot.conftest import offline_app


async def test_reply_check_repeats_and_reminders_run_at_start__FR_TRK_01(cfg, conn, monkeypatch):
    ran: list[str] = []

    async def check(context):
        ran.append("check")

    async def remind(context):
        ran.append("remind")

    monkeypatch.setattr(schedule, "reply_check_job", check)
    monkeypatch.setattr(schedule, "reminder_job", remind)
    monkeypatch.setattr(schedule, "FIRST_CHECK", 0.05)
    monkeypatch.setattr(schedule, "FIRST_REMINDERS", 0.05)
    app = offline_app(replace(cfg, reply_check_seconds=1), conn)
    await app.job_queue.start()
    try:
        async with asyncio.timeout(10):
            while ran.count("check") < 2 or "remind" not in ran:
                await asyncio.sleep(0.05)
        names = {j.name for j in app.job_queue.jobs()}
        assert {"reply_check", "reminders"} <= names
        assert ran.count("remind") == 1
    finally:
        await app.job_queue.stop(wait=False)
