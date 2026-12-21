"""Small helpers shared by handlers: the flow context and showing screens."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from telegram import CallbackQuery, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import ContextTypes

from agents.samples import SampleAgents
from bot.keyboards import markup
from orchestrator.context import Ctx
from orchestrator.screens import NEXT_STEP, Screen
from tools.mail import get_backend

log = logging.getLogger(__name__)

MAX_MESSAGE = 4000  # Telegram allows 4096 characters per message
MAX_CAPTION = 1000  # and 1024 under a file
UPLOAD_SECONDS = 120  # a deck is about 16 MB (the template's fonts and pictures)

__all__ = ["NEXT_STEP", "make_ctx", "not_ready", "send_screens", "split_messages"]


def not_ready_text(command: str) -> str:
    return f"{command} is not ready yet; it comes in a later build stage. {NEXT_STEP}"


Handler = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]


def not_ready(command: str) -> Handler:
    """A handler that says `command` is not built yet (placeholder until its stage)."""

    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(not_ready_text(command))

    handler.__name__ = f"not_ready_{command.strip('/')}"
    return handler


def make_ctx(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Ctx:
    """Everything the orchestrator needs for this update."""
    chat_id = update.effective_chat.id
    user = update.effective_user
    bot_data = context.bot_data
    if "agents" not in bot_data:
        bot_data["agents"] = SampleAgents()  # only when build_app did not set them (tests)

    async def say(text: str) -> None:
        await context.bot.send_message(chat_id=chat_id, text=text)

    return Ctx(
        conn=bot_data["db"],
        cfg=bot_data["cfg"],
        agents=bot_data["agents"],
        chat_id=chat_id,
        user_id=user.id,
        user_name=user.full_name,
        mail_factory=bot_data.get("mail_backend_factory", get_backend),
        say=say,
    )


def split_messages(lines: list[str], limit: int = MAX_MESSAGE) -> list[str]:
    """Join lines into as few messages as fit under `limit` characters each."""
    messages: list[str] = []
    current = ""
    for line in lines:
        while len(line) > limit:  # a very long line is cut into pieces
            if current:
                messages.append(current)
                current = ""
            messages.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            if current:
                messages.append(current)
            current = line
        else:
            current = candidate
    if current:
        messages.append(current)
    return messages


async def send_file(context: ContextTypes.DEFAULT_TYPE, chat_id: int, scr: Screen) -> None:
    """Send the screen's file. If Telegram does not take it, say so: it is still saved."""
    try:
        content = await asyncio.to_thread(scr.document.read_bytes)
        await context.bot.send_document(
            chat_id=chat_id,
            document=content,
            filename=scr.document.name,
            caption=scr.text[:MAX_CAPTION],
            reply_markup=markup(scr),
            read_timeout=UPLOAD_SECONDS,
            write_timeout=UPLOAD_SECONDS,
        )
    except (TelegramError, OSError) as err:
        log.warning("could not send %s: %s", scr.document.name, type(err).__name__)
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"{scr.document.name} is saved, but sending it in Telegram failed. If it "
            "does not arrive, open it here: /start > Existing outreach project > Documents.",
            reply_markup=markup(scr),
        )


async def send_screens(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    screens: list[Screen],
    query: CallbackQuery | None = None,
) -> None:
    """Show screens in order. A screen with edit=True replaces the pressed message;
    long text is split, with the buttons on the last part."""
    for i, scr in enumerate(screens):
        keyboard = markup(scr)
        if scr.document is not None:
            await send_file(context, chat_id, scr)
            continue
        if scr.edit and query is not None and i == 0 and len(scr.text) <= MAX_MESSAGE:
            try:
                await query.edit_message_text(scr.text, reply_markup=keyboard)
                continue
            except BadRequest:  # too old, or unchanged: send it as a new message
                log.info("could not edit the pressed message")
        parts = split_messages(scr.text.split("\n")) or [""]
        for n, part in enumerate(parts):
            last = n == len(parts) - 1
            await context.bot.send_message(
                chat_id=chat_id, text=part, reply_markup=keyboard if last else None
            )
