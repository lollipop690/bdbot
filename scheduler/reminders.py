"""The daily reminder job (FR-FUP-01): check for replies first, then draft what is due."""

from __future__ import annotations

import logging

from telegram.error import TelegramError
from telegram.ext import ContextTypes

from agents.base import AgentError
from bot.handlers.common import send_screens
from orchestrator import reminders
from orchestrator.context import Ctx
from scheduler.reply_check import check_and_notify, job_lock, owner_chat
from storage.models import Project
from tools import data
from tools.mail import get_backend

log = logging.getLogger(__name__)

RETRY_SECONDS = 3600

# A late run still happens (once): by default a job over 1 second late is skipped, which a
# busy start or a sleeping laptop easily causes.
LATE_IS_FINE = {"misfire_grace_time": None, "coalesce": True}


async def _say_nothing(text: str) -> None:
    """Jobs have no "Working…" message to show."""


def _ctx(context: ContextTypes.DEFAULT_TYPE, project: Project) -> Ctx:
    bot_data = context.bot_data
    return Ctx(
        conn=bot_data["db"],
        cfg=bot_data["cfg"],
        agents=bot_data["agents"],
        chat_id=owner_chat(bot_data["cfg"], project),
        user_id=project.owner_id,
        user_name=project.owner_name,
        mail_factory=bot_data.get("mail_backend_factory", get_backend),
        say=_say_nothing,
    )


async def reminder_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    conn = context.bot_data["db"]
    async with job_lock(context):
        if not reminders.due_projects(conn):
            return
        # Never remind a company whose reply is waiting in Gmail.
        result = await check_and_notify(context)
        if result.paused:
            log.info("reminders wait: the mailbox is not connected")
            return
        if not result.complete:
            log.info("reminders wait: Gmail is not reachable, trying again in an hour")
            context.job_queue.run_once(reminder_job, when=RETRY_SECONDS, job_kwargs=LATE_IS_FINE)
            return
        for project in reminders.due_projects(conn):
            if project.id in result.failed:
                continue
            email_id = None
            try:
                scr, email_id = await reminders.reminder_screen(_ctx(context, project), project)
            except AgentError as err:  # NFR-INT-02
                log.warning("reminder draft failed for project %s: %s", project.id, err)
                data.mark_reminder_failed(conn, project.id)
                scr = reminders.failed_screen(project, err.message)
            try:
                await send_screens(context, owner_chat(context.bot_data["cfg"], project), [scr])
            except TelegramError as err:  # the draft is kept and shown next time
                log.warning("reminder not shown, trying again later: %s", type(err).__name__)
                context.job_queue.run_once(
                    reminder_job, when=RETRY_SECONDS, job_kwargs=LATE_IS_FINE
                )
                return
            if email_id is not None:
                data.mark_reminder_shown(conn, email_id)
