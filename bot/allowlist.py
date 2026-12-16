"""Owner-only check that runs before every handler (FR-ACC-01, NFR-SEC-02).

The guard is registered in handler group -1, so it sees every update first. For
anyone not on the allowlist it replies "Access not allowed." and raises
ApplicationHandlerStop: no other handler runs, so no AI step, no email and
nothing stored. The check runs here on the server, from config, never from
anything the client sends. Only private chats are served: in a group the bot
stays silent, even for the owner, so project data never shows up there.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ApplicationHandlerStop, ContextTypes

log = logging.getLogger(__name__)

REFUSAL = "Access not allowed."


def is_allowed(user_id: int | None, allowlist: Iterable[int]) -> bool:
    """True only for a user ID on the allowlist."""  # FR-ACC-01
    return user_id is not None and user_id in allowlist


async def allowlist_guard(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Stop every update that does not come from an allowlisted user."""  # NFR-SEC-02
    cfg = context.bot_data["cfg"]
    user = update.effective_user if isinstance(update, Update) else None
    chat = update.effective_chat if isinstance(update, Update) else None

    if chat is not None and chat.type != ChatType.PRIVATE:
        # Private chats only: project data must never show up in a group, even for the owner.
        log.info("update from a non-private chat ignored")
        raise ApplicationHandlerStop

    if user is not None and is_allowed(user.id, cfg.allowlist_telegram_ids):
        return

    if user is None:
        # Channel posts, polls and similar updates with no sender: ignore quietly.
        log.info("update with no user ignored")
        raise ApplicationHandlerStop

    # Log the user ID only, never names or message text.
    log.warning("access refused for Telegram user %s", user.id)
    try:
        if update.callback_query is not None:
            await update.callback_query.answer(REFUSAL, show_alert=True)
        elif update.effective_message is not None:
            await update.effective_message.reply_text(REFUSAL)
    except Exception:  # the refusal reply must not let the update through
        log.warning("could not send refusal to Telegram user %s", user.id, exc_info=True)
    raise ApplicationHandlerStop
