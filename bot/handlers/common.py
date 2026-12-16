"""Small replies shared by handlers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from telegram import Update
from telegram.ext import ContextTypes

NEXT_STEP = "Send /start to open the menu."


def not_ready_text(command: str) -> str:
    return f"{command} is not ready yet; it comes in a later build stage. {NEXT_STEP}"


Handler = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]


def not_ready(command: str) -> Handler:
    """A handler that says `command` is not built yet (placeholder until its stage)."""

    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(not_ready_text(command))

    handler.__name__ = f"not_ready_{command.strip('/')}"
    return handler
