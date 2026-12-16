from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from cryptography.fernet import Fernet
from telegram import Update

from config import Config
from storage.db import connect

OWNER_ID = 111
STRANGER_ID = 999


@pytest.fixture
def cfg() -> Config:
    """Fake settings: no real token or key."""
    return Config(
        telegram_bot_token="123456:TEST-TOKEN",
        anthropic_api_key="test-anthropic-key",
        token_encryption_key=Fernet.generate_key().decode(),
        allowlist_telegram_ids=(OWNER_ID,),
        mail_provider="gmail",
        gmail_address="bot@gmail.com",
        gmail_app_password="testpassword",
    )


@pytest.fixture
def db(tmp_path):
    """A fresh database per test."""
    conn = connect(tmp_path / "bdbot.db")
    yield conn
    conn.close()


@pytest.fixture
def context(cfg, db):
    """A fake handler context with cfg and db in bot_data and an async bot."""
    ctx = MagicMock()
    ctx.bot_data = {"cfg": cfg, "db": db}
    ctx.bot = MagicMock()
    ctx.bot.send_message = AsyncMock()
    ctx.error = None
    return ctx


def make_message_update(user_id: int | None, text: str = "/start"):
    """A fake Update for a text message from `user_id` (None: no user)."""
    update = MagicMock(spec=Update)
    update.callback_query = None
    update.effective_user = None if user_id is None else MagicMock(id=user_id, full_name="Keane")
    update.effective_chat = MagicMock(id=user_id or 0, type="private")
    message = MagicMock()
    message.text = text
    message.reply_text = AsyncMock()
    update.effective_message = message
    update.message = message
    return update


def make_callback_update(user_id: int, data: str):
    """A fake Update for an inline button press from `user_id`."""
    update = MagicMock(spec=Update)
    update.effective_user = MagicMock(id=user_id, full_name="Keane")
    update.effective_chat = MagicMock(id=user_id, type="private")
    query = MagicMock()
    query.data = data
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    query.edit_message_reply_markup = AsyncMock()
    query.message = MagicMock()
    query.message.reply_text = AsyncMock()
    update.callback_query = query
    update.effective_message = query.message
    update.message = None
    return update


def offline_app(cfg, db=None):
    """A real Application ready for process_update, without calling Telegram.

    initialize() would call getMe; instead set the bot user and mark it ready.
    Without `db`, it gets a fresh in-memory database.
    """
    from telegram import User

    from bot.main import build_app

    app = build_app(cfg, db if db is not None else connect(":memory:"))
    app.bot._bot_user = User(id=1, is_bot=True, first_name="BDBot", username="bdbot_test_bot")
    app._initialized = True
    return app


def message_update(app, user_id: int, text: str, chat_type: str = "private"):
    """A real Update for a private text message (commands get a bot_command entity)."""
    entities = []
    if text.startswith("/"):
        entities = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
    data = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": 0,
            "chat": {"id": user_id if chat_type == "private" else -100, "type": chat_type},
            "from": {"id": user_id, "is_bot": False, "first_name": "X"},
            "text": text,
            "entities": entities,
        },
    }
    return Update.de_json(data, app.bot)
