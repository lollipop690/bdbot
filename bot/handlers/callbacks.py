"""Inline button presses and plain text messages: thin, the rules are in orchestrator/flow.py."""

from __future__ import annotations

import logging

from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from bot.handlers.account import on_account_button
from bot.handlers.common import make_ctx, send_screens
from bot.keyboards import ACCOUNT, parse_callback
from orchestrator import flow
from orchestrator.screens import STALE, TEXT_HINT

log = logging.getLogger(__name__)

STALE_BUTTON = STALE

__all__ = ["STALE_BUTTON", "TEXT_HINT", "on_button", "on_text"]


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()  # NFR-PERF-01: acknowledge at once
    action, args = parse_callback(query.data)
    chat_id = update.effective_chat.id

    if action == ACCOUNT and len(args) == 1:
        # Drop the buttons first, so Reconnect cannot be pressed twice at once.
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except BadRequest:
            log.info("could not remove old buttons")
        if not await on_account_button(update, context, args[0]):
            await context.bot.send_message(chat_id=chat_id, text=STALE)
        return

    screens = await flow.press(make_ctx(update, context), action, args)
    if not (screens and screens[0].edit):
        # Drop the old buttons, so they cannot be pressed twice.
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except BadRequest:  # no buttons left, or the message is too old
            log.info("could not remove old buttons")
    await send_screens(context, chat_id, screens, query)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text: give it to the step that waits for it, if any."""
    text = update.effective_message.text or ""
    screens = await flow.handle_text(make_ctx(update, context), text)
    await send_screens(context, update.effective_chat.id, screens)
