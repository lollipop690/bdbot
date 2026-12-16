"""/back: go back to an earlier stage until the email is sent (FR-NAV-01)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.common import make_ctx, send_screens
from orchestrator import flow


async def back_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    screens = await flow.back_command(make_ctx(update, context))
    await send_screens(context, update.effective_chat.id, screens)
