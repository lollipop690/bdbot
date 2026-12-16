"""/setup, /account, Reconnect and Disconnect in Telegram (FR-GML-01 to 04)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.handlers.account import (
    CHECKING,
    DISCONNECTED,
    NOT_SET_UP,
    RECONNECT_NOTICE,
    REJECTED,
    UNREACHABLE,
    account_command,
    connected_text,
    send_reconnect_notice,
    setup_command,
)
from bot.handlers.callbacks import on_button
from tests.fakes.fake_gmail import FakeGmail
from tools import data
from tools.gmail import GmailBackend

from .conftest import OWNER_ID, make_callback_update, make_message_update

ME = "bot@gmail.com"


@pytest.fixture
def box(cfg):
    return FakeGmail(address=ME, password=cfg.gmail_app_password)


@pytest.fixture
def mail_context(context, box):
    context.bot_data["mail_backend_factory"] = lambda cfg: GmailBackend(
        cfg.gmail_address,
        cfg.gmail_app_password,
        smtp_factory=box.smtp,
        imap_factory=box.imap,
        sleep=lambda s: None,
    )
    return context


def sent_texts(context) -> list[str]:
    return [c.kwargs["text"] for c in context.bot.send_message.await_args_list]


async def test_setup_connects__FR_GML_01(mail_context):
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    assert sent_texts(mail_context) == [CHECKING, connected_text(ME, mail_context.bot_data["cfg"])]
    assert "Gmail connected: bot@gmail.com" in connected_text(ME)
    assert "Test mode: off" in sent_texts(mail_context)[-1]


async def test_setup_rejected_shows_fix_without_password__FR_GML_02(mail_context, box, cfg):
    box.password = "other"
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    texts = sent_texts(mail_context)
    assert texts[-1] == REJECTED
    assert "apppasswords" in REJECTED and "/setup" in REJECTED
    assert all(cfg.gmail_app_password not in t for t in texts)


async def test_setup_unreachable(mail_context, box):
    box.smtp_down = True
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    assert sent_texts(mail_context)[-1] == UNREACHABLE


async def test_account_before_setup__FR_GML_03(mail_context):
    update = make_message_update(OWNER_ID, "/account")
    await account_command(update, mail_context)
    update.effective_message.reply_text.assert_awaited_once_with(NOT_SET_UP)


async def test_account_shows_state_and_buttons__FR_GML_03(mail_context):
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    update = make_message_update(OWNER_ID, "/account")
    await account_command(update, mail_context)
    call = update.effective_message.reply_text.await_args
    assert "Mailbox: Gmail (bot@gmail.com)" in call.args[0]
    assert "State: connected" in call.args[0] and "Singapore time" in call.args[0]
    assert "Test mode: off" in call.args[0]
    labels = [b.text for row in call.kwargs["reply_markup"].inline_keyboard for b in row]
    assert labels == ["Reconnect", "Disconnect"]


async def test_disconnect_button__FR_GML_03(mail_context, db):
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    await on_button(make_callback_update(OWNER_ID, "acct:disconnect"), mail_context)
    assert sent_texts(mail_context)[-1] == DISCONNECTED
    assert data.get_mailbox(db).state == "disconnected"
    update = make_message_update(OWNER_ID, "/account")
    await account_command(update, mail_context)
    labels = [
        b.text
        for row in update.effective_message.reply_text.await_args.kwargs[
            "reply_markup"
        ].inline_keyboard
        for b in row
    ]
    assert labels == ["Reconnect"]


async def test_reconnect_button__FR_GML_04(mail_context, db):
    await setup_command(make_message_update(OWNER_ID, "/setup"), mail_context)
    await on_button(make_callback_update(OWNER_ID, "acct:disconnect"), mail_context)
    update = make_callback_update(OWNER_ID, "acct:reconnect")
    await on_button(update, mail_context)
    update.callback_query.edit_message_reply_markup.assert_awaited_once_with(reply_markup=None)
    assert sent_texts(mail_context)[-1] == connected_text(ME, mail_context.bot_data["cfg"])
    assert data.get_mailbox(db).state == "connected"


async def test_unknown_account_button_is_stale(mail_context):
    await on_button(make_callback_update(OWNER_ID, "acct:explode"), mail_context)
    assert "no longer works" in sent_texts(mail_context)[-1]


async def test_reconnect_notice_to_owner__FR_GML_04(cfg):
    bot = MagicMock()
    bot.send_message = AsyncMock()
    await send_reconnect_notice(bot, cfg)
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["chat_id"] == OWNER_ID and kwargs["text"] == RECONNECT_NOTICE
    assert "drafts are kept" in RECONNECT_NOTICE
    assert kwargs["reply_markup"].inline_keyboard[0][0].callback_data == "acct:reconnect"


def test_test_mode_on_text__FR_GML_05(cfg):
    from dataclasses import replace

    from bot.handlers.account import test_mode_text

    on = replace(cfg, gmail_test_recipients=("a@gmail.com", "b@gmail.com"))
    assert test_mode_text(on).startswith("Test mode: on (sends only to the 2 address")
