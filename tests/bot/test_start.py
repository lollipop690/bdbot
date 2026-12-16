"""/start menu, button and text handling in the bot layer (FR-MENU-01)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from telegram.error import BadRequest
from telegram.ext import ExtBot

from bot.handlers.callbacks import STALE_BUTTON, TEXT_HINT, on_button, on_text
from bot.handlers.start import START_TEXT, start_command
from orchestrator.projects import NO_PROJECTS
from orchestrator.screens import ASK_PROJECT_NAME

from .conftest import (
    OWNER_ID,
    make_callback_update,
    make_message_update,
    message_update,
    offline_app,
)


async def test_start_shows_both_buttons__FR_MENU_01(context):
    update = make_message_update(OWNER_ID, "/start")
    await start_command(update, context)
    call = update.effective_message.reply_text.await_args
    assert call.args[0] == START_TEXT
    labels = [b.text for row in call.kwargs["reply_markup"].inline_keyboard for b in row]
    assert labels == ["New outreach project", "Existing outreach project"]


async def test_start_through_app__FR_MENU_01(cfg):
    app = offline_app(cfg)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, OWNER_ID, "/start"))
    kwargs = send.await_args.kwargs
    assert kwargs["text"] == START_TEXT
    assert kwargs["reply_markup"].inline_keyboard[0][0].text == "New outreach project"


async def test_new_project_button_asks_for_name__FR_MENU_02(context):
    update = make_callback_update(OWNER_ID, "menu:new")
    await on_button(update, context)
    query = update.callback_query
    query.answer.assert_awaited_once()
    query.edit_message_reply_markup.assert_awaited_once_with(reply_markup=None)
    context.bot.send_message.assert_awaited_once_with(
        chat_id=OWNER_ID, text=ASK_PROJECT_NAME, reply_markup=None
    )


async def test_existing_with_no_projects__FR_MENU_04(context):
    update = make_callback_update(OWNER_ID, "menu:existing")
    await on_button(update, context)
    kwargs = context.bot.send_message.await_args.kwargs
    assert kwargs["text"] == NO_PROJECTS
    assert kwargs["reply_markup"].inline_keyboard[0][0].text == "New outreach project"


async def test_unknown_button_removes_keyboard(context):
    update = make_callback_update(OWNER_ID, "sel:12:3")
    await on_button(update, context)
    query = update.callback_query
    query.edit_message_reply_markup.assert_awaited_once_with(reply_markup=None)
    context.bot.send_message.assert_awaited_once_with(
        chat_id=OWNER_ID, text=STALE_BUTTON, reply_markup=None
    )


async def test_old_message_edit_failure_still_answers(context):
    """A press on a message Telegram will not edit (too old, no buttons left) still replies."""
    for data, expected in (("menu:new", ASK_PROJECT_NAME), ("old:1", STALE_BUTTON)):
        context.bot.send_message.reset_mock()
        update = make_callback_update(OWNER_ID, data)
        update.callback_query.message = None  # inaccessible message
        update.callback_query.edit_message_text.side_effect = BadRequest("message can't be edited")
        update.callback_query.edit_message_reply_markup.side_effect = BadRequest("not modified")
        await on_button(update, context)
        context.bot.send_message.assert_awaited_once_with(
            chat_id=OWNER_ID, text=expected, reply_markup=None
        )


async def test_plain_text_says_what_to_do(context):
    update = make_message_update(OWNER_ID, "hello")
    await on_text(update, context)
    context.bot.send_message.assert_awaited_once_with(
        chat_id=OWNER_ID, text=TEXT_HINT, reply_markup=None
    )
