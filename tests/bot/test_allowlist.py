"""Allowlist check (FR-ACC-01, NFR-SEC-02)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from telegram import Update
from telegram.ext import ApplicationHandlerStop, ExtBot, MessageHandler, filters

from bot.allowlist import REFUSAL, allowlist_guard, is_allowed
from bot.main import build_app

from .conftest import OWNER_ID, STRANGER_ID, make_callback_update, make_message_update


def test_is_allowed__FR_ACC_01():
    assert is_allowed(111, (111,))
    assert not is_allowed(999, (111,))
    assert not is_allowed(None, (111,))
    assert not is_allowed(111, ())


async def test_owner_passes__FR_ACC_01(context):
    update = make_message_update(OWNER_ID)
    await allowlist_guard(update, context)  # no exception: other handlers run
    update.effective_message.reply_text.assert_not_called()


async def test_stranger_message_refused__FR_ACC_01(context):
    update = make_message_update(STRANGER_ID, "hello")
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(REFUSAL)


async def test_stranger_button_refused__NFR_SEC_02(context):
    update = make_callback_update(STRANGER_ID, "menu:new")
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)
    update.callback_query.answer.assert_awaited_once_with(REFUSAL, show_alert=True)
    update.callback_query.edit_message_text.assert_not_called()


async def test_update_without_user_stopped_silently__NFR_SEC_02(context):
    update = make_message_update(None)
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)
    update.effective_message.reply_text.assert_not_called()


async def test_refusal_send_failure_still_stops__FR_ACC_01(context):
    update = make_message_update(STRANGER_ID)
    update.effective_message.reply_text.side_effect = RuntimeError("network down")
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)


async def test_refusal_logs_user_id_only__FR_ACC_01(context, caplog):
    update = make_message_update(STRANGER_ID, "secret plans")
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)
    assert str(STRANGER_ID) in caplog.text
    assert "secret plans" not in caplog.text


def _real_update(app, user_id: int, text: str = "/start") -> Update:
    data = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": 0,
            "chat": {"id": user_id, "type": "private"},
            "from": {"id": user_id, "is_bot": False, "first_name": "X"},
            "text": text,
        },
    }
    return Update.de_json(data, app.bot)


@pytest.mark.parametrize(
    ("user_id", "handler_runs", "refused"),
    [(OWNER_ID, True, False), (STRANGER_ID, False, True)],
)
async def test_guard_runs_before_every_handler__NFR_SEC_02(cfg, user_id, handler_runs, refused):
    """Through the real Application: a stranger's update never reaches a handler."""
    app = build_app(cfg)
    reached = AsyncMock()
    app.add_handler(MessageHandler(filters.ALL, reached))
    app._initialized = True  # skip initialize(): it would call Telegram
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(_real_update(app, user_id))
    assert reached.called is handler_runs
    if refused:
        assert send.await_args.kwargs["text"] == REFUSAL
    else:
        send.assert_not_called()
