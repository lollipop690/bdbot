"""/start command: opens the start menu (FR-MENU-01)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards import start_menu
from orchestrator import flow

START_TEXT = "New or existing project?"  # workflow doc wording


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show New outreach project and Existing outreach project (FR-MENU-01)."""
    flow.reset_chat(context.bot_data["db"], update.effective_chat.id)
    await update.effective_message.reply_text(START_TEXT, reply_markup=start_menu())
