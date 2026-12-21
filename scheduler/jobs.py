"""Register the background jobs with the bot's job queue."""

from __future__ import annotations

from datetime import time, timedelta, timezone

from telegram.ext import JobQueue

from config import Config
from scheduler.reminders import reminder_job
from scheduler.reply_check import reply_check_job

SGT = timezone(timedelta(hours=8), "SGT")  # NFR-LOC-01
REMINDER_TIME = time(9, 0, tzinfo=SGT)
FIRST_CHECK = 30  # seconds after start
FIRST_REMINDERS = 120  # also once after start: the laptop may be off at 09:00

# A run missed while the laptop slept happens once on waking, instead of being skipped.
LATE_IS_FINE = {"misfire_grace_time": None, "coalesce": True}


def add_jobs(queue: JobQueue, cfg: Config) -> None:
    queue.run_repeating(  # FR-TRK-01: every 15 minutes (REPLY_CHECK_SECONDS)
        reply_check_job,
        interval=cfg.reply_check_seconds,
        first=FIRST_CHECK,
        name="reply_check",
        job_kwargs=LATE_IS_FINE,
    )
    queue.run_daily(  # FR-FUP-01
        reminder_job, time=REMINDER_TIME, name="reminders", job_kwargs=LATE_IS_FINE
    )
    queue.run_once(reminder_job, when=FIRST_REMINDERS, name="reminders_at_start")
