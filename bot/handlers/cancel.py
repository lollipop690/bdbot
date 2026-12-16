"""/cancel: cancel the open project; it is kept and can be reopened (FR-NAV-04)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.common import make_ctx, send_screens
from orchestrator import flow


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    screens = await flow.cancel_command(make_ctx(update, context))
    await send_screens(context, update.effective_chat.id, screens)
