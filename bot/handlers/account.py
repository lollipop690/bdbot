"""/setup and /account for the Gmail mailbox (FR-GML-01 to 04).

Thin: the checks live in auth/mailbox.py. Texts never contain the app password.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from telegram import Bot, Update
from telegram.ext import ContextTypes

from auth import mailbox
from bot.keyboards import account_buttons, reconnect_button
from config import Config
from tools.mail import get_backend

SGT = timezone(timedelta(hours=8), "SGT")  # Singapore has no daylight saving

CHECKING = "Checking your Gmail login…"
FIX_STEPS = (
    "To fix it:\n"
    "1. Create a new app password at https://myaccount.google.com/apppasswords\n"
    "2. Put it in .env as GMAIL_APP_PASSWORD\n"
    "3. Run: docker compose up -d\n"
)
REJECTED = (
    "Gmail rejected the app password, so the bot cannot send or read mail.\n"
    + FIX_STEPS
    + "4. Send /setup again."
)  # FR-GML-02
UNREACHABLE = "I could not reach Gmail. Check the internet connection, then send /setup again."
FAILED = "Gmail did not work as expected. Send /setup to try again; if it keeps failing, check the log."
NOT_SET_UP = "No mailbox is connected yet. Send /setup to connect your Gmail."
DISCONNECTED = (
    "Gmail disconnected. Sending and reply checks are off until you send /setup or press "
    "Reconnect. To cut off access completely, delete the app password in your Google account."
)
RECONNECT_NOTICE = (
    "Gmail rejected the app password, so sending and reply checks are paused. "
    "Your drafts are kept.\n" + FIX_STEPS + "4. Press Reconnect."
)  # FR-GML-04

STATE_TEXT = {
    "connected": "connected",
    "disconnected": "disconnected (sending and reply checks are off)",
    "rejected": "login rejected (make a new app password, then press Reconnect)",
}


def test_mode_text(cfg: Config) -> str:
    """FR-GML-05: say which mode the bot is in."""
    n = len(cfg.gmail_test_recipients)
    if n:
        return f"Test mode: on (sends only to the {n} address(es) in GMAIL_TEST_RECIPIENTS)"
    return "Test mode: off (sends to any address after Approve & Send)"


def connected_text(address: str, cfg: Config | None = None) -> str:
    mode = f"\n{test_mode_text(cfg)}" if cfg is not None else ""
    return f"Gmail connected: {address}{mode}\nSend /start to open the menu."  # FR-GML-01


def _when(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone(SGT).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return iso


def account_text(m, cfg: Config) -> str:
    state = STATE_TEXT.get(m.state, m.state)
    return (
        f"Mailbox: Gmail ({m.address})\n"
        f"State: {state}\n"
        f"Last checked: {_when(m.checked_at)} (Singapore time)\n"
        f"{test_mode_text(cfg)}"
    )


def _factory(context: ContextTypes.DEFAULT_TYPE):
    return context.bot_data.get("mail_backend_factory", get_backend)


async def _connect_and_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    await context.bot.send_message(chat_id=chat_id, text=CHECKING)  # NFR-PERF-01
    result = await mailbox.connect(
        context.bot_data["db"], context.bot_data["cfg"], backend_factory=_factory(context)
    )
    if result.ok:
        text = connected_text(result.address, context.bot_data["cfg"])
    else:
        text = {"rejected": REJECTED, "unreachable": UNREACHABLE}.get(result.problem, FAILED)
    await context.bot.send_message(chat_id=chat_id, text=text)


async def setup_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/setup: check the Gmail login and confirm the address (FR-GML-01, FR-GML-02)."""
    await _connect_and_reply(update, context)


async def account_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/account: address, state, Reconnect and Disconnect (FR-GML-03)."""
    m = mailbox.status(context.bot_data["db"])
    if m is None:
        await update.effective_message.reply_text(NOT_SET_UP)
        return
    await update.effective_message.reply_text(
        account_text(m, context.bot_data["cfg"]), reply_markup=account_buttons(m.state == "connected")
    )


async def on_account_button(
    update: Update, context: ContextTypes.DEFAULT_TYPE, choice: str
) -> bool:
    """Reconnect or Disconnect pressed. False if the choice is unknown."""
    if choice == "reconnect":
        await _connect_and_reply(update, context)
        return True
    if choice == "disconnect":
        mailbox.disconnect(context.bot_data["db"], context.bot_data["cfg"])
        await context.bot.send_message(chat_id=update.effective_chat.id, text=DISCONNECTED)
        return True
    return False


async def send_reconnect_notice(bot: Bot, cfg: Config) -> None:
    """FR-GML-04: tell the owner mail is paused, with a Reconnect button. Called by the
    send step and the reply check when mailbox.LoginRejected.notify_owner is True."""
    await bot.send_message(
        chat_id=cfg.owner_chat_id, text=RECONNECT_NOTICE, reply_markup=reconnect_button()
    )
