"""Inline button presses and plain text messages.

Stage 2: the start menu buttons are placeholders. Project creation (FR-MENU-02)
and the project list (FR-MENU-04) come with storage and the orchestrator.
"""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.common import NEXT_STEP
from bot.keyboards import EXISTING_PROJECT, MENU, NEW_PROJECT, parse_callback

MENU_CHOICES = {"new": NEW_PROJECT, "existing": EXISTING_PROJECT}
STALE_BUTTON = f"This button no longer works. {NEXT_STEP}"
TEXT_HINT = f"I am not waiting for any text right now. {NEXT_STEP}"


def placeholder_text(label: str) -> str:
    return f"{label} is not ready yet; it comes in a later build stage. {NEXT_STEP}"


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    action, args = parse_callback(query.data)

    if action == MENU and len(args) == 1 and args[0] in MENU_CHOICES:
        label = MENU_CHOICES[args[0]]
        # Show the choice and drop the buttons, so they cannot be pressed twice.
        await query.edit_message_text(f"You chose: {label}")
        await query.message.reply_text(placeholder_text(label))
        return

    await query.edit_message_reply_markup(reply_markup=None)
    await query.message.reply_text(STALE_BUTTON)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text when no step is waiting for it."""
    await update.effective_message.reply_text(TEXT_HINT)
