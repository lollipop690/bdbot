"""Inline button presses and plain text messages.

New outreach project asks for a name and saves the project (FR-MENU-02).
Existing outreach project (FR-MENU-04) is still a placeholder until Stage 5.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from bot.handlers.account import on_account_button
from bot.handlers.common import NEXT_STEP
from bot.keyboards import ACCOUNT, EXISTING_PROJECT, MENU, NEW_PROJECT, parse_callback
from orchestrator import flow

log = logging.getLogger(__name__)

MENU_CHOICES = {"new": NEW_PROJECT, "existing": EXISTING_PROJECT}
STALE_BUTTON = f"This button no longer works. {NEXT_STEP}"
TEXT_HINT = f"I am not waiting for any text right now. {NEXT_STEP}"
ASK_PROJECT_NAME = "Type a name for the new project."
NAME_TOO_LONG = (
    f"That name is too long ({flow.MAX_NAME} characters at most). Type a shorter name."
)


def project_saved_text(name: str) -> str:
    return (
        f'Project "{name}" saved. Finding or entering a company comes in a later build stage. '
        "Send /status to see your projects."
    )


def placeholder_text(label: str) -> str:
    return f"{label} is not ready yet; it comes in a later build stage. {NEXT_STEP}"


async def _reply(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    """Send to the chat directly: the pressed message may be too old to reply to."""
    await context.bot.send_message(chat_id=update.effective_chat.id, text=text)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    action, args = parse_callback(query.data)

    if action == MENU and len(args) == 1 and args[0] in MENU_CHOICES:
        label = MENU_CHOICES[args[0]]
        # Show the choice and drop the buttons, so they cannot be pressed twice.
        try:
            await query.edit_message_text(f"You chose: {label}")
        except BadRequest:  # message too old, deleted or already edited
            log.info("could not edit the pressed message")
        if args[0] == "new":
            flow.begin_new_project(context.bot_data["db"], update.effective_chat.id)
            await _reply(update, context, ASK_PROJECT_NAME)
        else:
            await _reply(update, context, placeholder_text(label))
        return

    if action == ACCOUNT and len(args) == 1:
        # Drop the buttons first, so Reconnect cannot be pressed twice at once.
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except BadRequest:
            log.info("could not remove old buttons")
        if await on_account_button(update, context, args[0]):
            return
        await _reply(update, context, STALE_BUTTON)
        return

    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except BadRequest:  # no buttons left, or the message is too old
        log.info("could not remove old buttons")
    await _reply(update, context, STALE_BUTTON)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text: give it to the step that waits for it, if any."""
    user = update.effective_user
    result = flow.handle_text(
        context.bot_data["db"],
        update.effective_chat.id,
        user.id,
        user.full_name,
        update.effective_message.text or "",
    )
    if result.kind == "created" and result.project is not None:
        await update.effective_message.reply_text(project_saved_text(result.project.name))
    elif result.kind == "name_too_long":
        await update.effective_message.reply_text(NAME_TOO_LONG)
    else:
        await update.effective_message.reply_text(TEXT_HINT)
