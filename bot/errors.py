"""Global error handler: log the details, tell Keane what failed and what to do (NFR-USE-02).

Telegram messages never contain stack traces, error text or secrets; the full
traceback goes to the log only (where secrets are masked by log_setup).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.error import BadRequest, Forbidden, NetworkError, TimedOut
from telegram.ext import ContextTypes

from bot.allowlist import is_allowed

log = logging.getLogger(__name__)

LOG_HINT = "If it keeps happening, check the log with: docker compose logs bdbot"


def error_message(error: BaseException | None) -> str:
    """Plain words: what went wrong, then what to do next."""
    if isinstance(error, TimedOut):
        return "Telegram took too long to answer. Wait a minute, then try again."
    if isinstance(error, (BadRequest, Forbidden)):  # BadRequest is a NetworkError: check first
        return (
            "Telegram did not accept a message from the bot. "
            f"Send /start to open the menu and try again. {LOG_HINT}"
        )
    if isinstance(error, NetworkError):
        return "The bot could not reach Telegram. Check the internet connection, then try again."
    return (
        "Something went wrong while handling your last action. "
        f"Try again, or send /start to open the menu. {LOG_HINT}"
    )


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    cfg = context.bot_data["cfg"]

    if update is None and isinstance(error, NetworkError):
        # Polling lost the connection; PTB retries by itself and a message would fail too.
        log.warning("Telegram connection problem: %s", type(error).__name__)
        return

    log.error("error while handling an update", exc_info=error)

    if isinstance(update, Update):
        user = update.effective_user
        chat = update.effective_chat
        if user is None or chat is None or not is_allowed(user.id, cfg.allowlist_telegram_ids):
            return  # never message anyone but the owner (FR-ACC-01)
        chat_id = chat.id
    else:
        chat_id = cfg.owner_chat_id  # background job errors go to the owner

    try:
        await context.bot.send_message(chat_id=chat_id, text=error_message(error))
    except Exception:
        log.warning("could not send the error message to Telegram", exc_info=True)
