"""The 15-minute reply check job (FR-TRK-01): run the check, send the notices."""

from __future__ import annotations

import asyncio
import logging

from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import ContextTypes

from bot.handlers.account import send_reconnect_notice
from bot.handlers.common import send_screens
from config import Config
from orchestrator import tracking
from storage.models import Project
from tools import data
from tools.mail import get_backend

log = logging.getLogger(__name__)


def owner_chat(cfg: Config, project: Project) -> int:
    """The project owner's private chat; never anyone off the allowlist (FR-ACC-01)."""
    if project.owner_id in cfg.allowlist_telegram_ids:
        return project.owner_id
    return cfg.owner_chat_id


def job_lock(context: ContextTypes.DEFAULT_TYPE) -> asyncio.Lock:
    """One job at a time: the reminder job checks for replies too."""
    return context.bot_data.setdefault("job_lock", asyncio.Lock())


async def send_notices(context: ContextTypes.DEFAULT_TYPE) -> None:
    """FR-TRK-02: one message per reply, oldest first. What Telegram does not take now is
    sent on the next check."""
    conn, cfg = context.bot_data["db"], context.bot_data["cfg"]
    for reply in data.unsent_notices(conn):
        project = data.get_project(conn, reply.project_id)
        scr = tracking.notice_screen(project, reply)
        try:
            await send_screens(context, owner_chat(cfg, project), [scr])
        except (BadRequest, Forbidden) as err:  # only this one: the others must still go out
            log.warning("reply notice %s refused: %s", reply.id, type(err).__name__)
            continue
        except TelegramError as err:
            log.warning("reply notice not sent, trying again later: %s", type(err).__name__)
            return
        data.mark_notified(conn, reply.id)


async def check_and_notify(context: ContextTypes.DEFAULT_TYPE) -> tracking.CheckResult:
    """One round. The caller holds job_lock."""
    conn, cfg = context.bot_data["db"], context.bot_data["cfg"]
    factory = context.bot_data.get("mail_backend_factory", get_backend)
    result = await tracking.check_all(conn, cfg, factory)
    if result.reconnect:  # FR-GML-04: once per rejection
        try:
            await send_reconnect_notice(context.bot, cfg)
        except TelegramError:
            # /account and Approve & Send also show that the login was rejected.
            log.warning("could not send the Reconnect message", exc_info=True)
    await send_notices(context)
    return result


async def reply_check_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    async with job_lock(context):
        await check_and_notify(context)
