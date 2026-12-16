"""Allowlist check (FR-ACC-01, NFR-SEC-02)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from telegram.ext import ApplicationHandlerStop, ExtBot, MessageHandler, filters

from bot.allowlist import REFUSAL, allowlist_guard, is_allowed

from .conftest import (
    OWNER_ID,
    STRANGER_ID,
    make_callback_update,
    make_message_update,
    message_update,
    offline_app,
)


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


@pytest.mark.parametrize(
    ("user_id", "handler_runs", "refused"),
    [(OWNER_ID, True, False), (STRANGER_ID, False, True)],
)
async def test_guard_runs_before_every_handler__NFR_SEC_02(cfg, user_id, handler_runs, refused):
    """Through the real Application: a stranger's update never reaches a handler."""
    app = offline_app(cfg)
    reached = AsyncMock()
    app.add_handler(MessageHandler(filters.ALL, reached), group=1)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, user_id, "hello"))
    assert reached.called is handler_runs
    texts = [c.kwargs["text"] for c in send.await_args_list]
    if refused:
        assert texts == [REFUSAL]  # the refusal and nothing else
    else:
        assert REFUSAL not in texts


async def test_owner_in_group_ignored__NFR_SEC_02(context):
    """Private chats only: even the owner gets no reply in a group."""
    update = make_message_update(OWNER_ID)
    update.effective_chat.type = "group"
    with pytest.raises(ApplicationHandlerStop):
        await allowlist_guard(update, context)
    update.effective_message.reply_text.assert_not_called()


async def test_group_update_reaches_no_handler__NFR_SEC_02(cfg):
    app = offline_app(cfg)
    reached = AsyncMock()
    app.add_handler(MessageHandler(filters.ALL, reached), group=1)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, OWNER_ID, "/start", chat_type="supergroup"))
    reached.assert_not_called()
    send.assert_not_called()
