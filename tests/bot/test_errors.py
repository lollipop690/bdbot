"""Global error handler (NFR-USE-02)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from telegram.error import BadRequest, Forbidden, NetworkError, TimedOut
from telegram.ext import CommandHandler, ExtBot

from bot.errors import error_message, on_error

from .conftest import OWNER_ID, STRANGER_ID, make_message_update, message_update, offline_app


@pytest.mark.parametrize(
    "error",
    [TimedOut(), BadRequest("x"), Forbidden("x"), NetworkError("x"), ValueError("x"), None],
)
def test_every_error_message_says_what_to_do__NFR_USE_02(error):
    text = error_message(error)
    assert any(w in text for w in ("try again", "Try again", "Send /start", "Wait"))
    assert "Traceback" not in text


def test_message_never_shows_error_text__NFR_USE_02():
    assert "sk-secret" not in error_message(RuntimeError("sk-secret in here"))


async def test_owner_told_what_went_wrong__NFR_USE_02(context):
    context.error = RuntimeError("boom")
    await on_error(make_message_update(OWNER_ID), context)
    kwargs = context.bot.send_message.await_args.kwargs
    assert kwargs["chat_id"] == OWNER_ID
    assert kwargs["text"] == error_message(context.error)


async def test_stranger_never_messaged__FR_ACC_01(context):
    context.error = RuntimeError("boom")
    await on_error(make_message_update(STRANGER_ID), context)
    context.bot.send_message.assert_not_called()


async def test_job_error_goes_to_owner__NFR_USE_02(context):
    context.error = RuntimeError("job failed")
    await on_error(None, context)
    assert context.bot.send_message.await_args.kwargs["chat_id"] == OWNER_ID


async def test_polling_network_error_only_logged(context, caplog):
    context.error = NetworkError("connection lost")
    await on_error(None, context)
    context.bot.send_message.assert_not_called()
    assert "connection problem" in caplog.text


async def test_send_failure_does_not_raise(context):
    context.error = RuntimeError("boom")
    context.bot.send_message.side_effect = NetworkError("down")
    await on_error(make_message_update(OWNER_ID), context)  # no exception


async def test_handler_crash_reaches_owner_through_app__NFR_USE_02(cfg):
    """A handler that raises: the real Application calls on_error, which messages the owner."""
    app = offline_app(cfg)

    async def crash(update, context):
        raise RuntimeError("boom")

    app.add_handler(CommandHandler("crash", crash), group=1)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, OWNER_ID, "/crash"))
    texts = [c.kwargs["text"] for c in send.await_args_list]
    assert error_message(RuntimeError()) in texts
