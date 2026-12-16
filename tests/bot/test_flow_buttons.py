"""Bot layer for the stage flow: screens rendered as messages and buttons."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from telegram import Update
from telegram.ext import ExtBot

from bot.handlers.callbacks import on_button
from bot.handlers.common import send_screens
from orchestrator.screens import Screen, btn, screen
from tools import data

from .conftest import OWNER_ID, make_callback_update, offline_app


async def test_toggle_edits_the_pressed_message__FR_MAT_03(context, db):
    p = data.create_project(db, "P", OWNER_ID, "Keane")
    data.set_company(db, p.id, "Acme")
    data.set_stage(db, p.id, "match")
    update = make_callback_update(OWNER_ID, f"edpf:{p.id}")
    await on_button(update, context)
    query = update.callback_query
    query.edit_message_text.assert_awaited_once()
    markup = query.edit_message_text.await_args.kwargs["reply_markup"]
    assert [r[0].text for r in markup.inline_keyboard][-1] == "Done"
    query.edit_message_reply_markup.assert_not_awaited()
    context.bot.send_message.assert_not_awaited()


async def test_long_text_split_with_buttons_last(context):
    long = "\n".join(["x" * 100] * 100)  # about 10,000 characters
    await send_screens(context, OWNER_ID, [screen(long, [btn("Continue", "next", 1, "research")])])
    calls = context.bot.send_message.await_args_list
    assert len(calls) == 3
    assert all(len(c.kwargs["text"]) <= 4000 for c in calls)
    assert [c.kwargs["reply_markup"] is None for c in calls] == [True, True, False]


async def test_send_screens_in_order(context):
    await send_screens(context, OWNER_ID, [Screen("one"), Screen("two")])
    assert [c.kwargs["text"] for c in context.bot.send_message.await_args_list] == ["one", "two"]


def _press(app, data_: str, user_id: int = OWNER_ID):
    return Update.de_json(
        {
            "update_id": 2,
            "callback_query": {
                "id": "q1",
                "from": {"id": user_id, "is_bot": False, "first_name": "K"},
                "chat_instance": "c",
                "data": data_,
                "message": {
                    "message_id": 5,
                    "date": 0,
                    "chat": {"id": user_id, "type": "private"},
                    "text": "old",
                },
            },
        },
        app.bot,
    )


async def test_have_a_company_through_app__FR_MENU_03(cfg, db):
    p = data.create_project(db, "P", OWNER_ID, "Keane")
    app = offline_app(cfg, db)
    with (
        patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send,
        patch.object(ExtBot, "answer_callback_query", new_callable=AsyncMock),
        patch.object(ExtBot, "edit_message_reply_markup", new_callable=AsyncMock),
    ):
        await app.process_update(_press(app, f"how:{p.id}:have"))
    assert send.await_args.kwargs["text"] == "Type the company name."
    assert data.get_chat_state(db, OWNER_ID).awaiting == "company"


async def test_stranger_button_refused__FR_ACC_01(cfg, db):
    p = data.create_project(db, "P", OWNER_ID, "Keane")
    app = offline_app(cfg, db)
    with patch.object(ExtBot, "answer_callback_query", new_callable=AsyncMock) as answer:
        await app.process_update(_press(app, f"cancel:{p.id}", user_id=999))
    assert answer.await_args.kwargs.get("show_alert") is True
    assert data.get_project(db, p.id).stage == "draft"
