"""/update_status (and "/update status"): the only way to set project status (FR-STS-01, 02)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.common import make_ctx, send_screens
from orchestrator import flow


async def update_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    screens = await flow.update_status_command(make_ctx(update, context))
    await send_screens(context, update.effective_chat.id, screens)
