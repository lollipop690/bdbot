import logging
from unittest.mock import MagicMock

import pytest

from log_setup import MASK, setup_logging

TOKEN = "123456:fake-telegram-token"
KEY = "sk-fake-anthropic-key"


@pytest.fixture
def log_file(tmp_path):
    path = tmp_path / "data" / "bdbot.log"
    setup_logging([TOKEN, KEY, ""], path, "INFO")
    yield path
    remove_bdbot_handlers()


def remove_bdbot_handlers() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "bdbot", False):
            root.removeHandler(handler)
            handler.close()


def read(path) -> str:
    for handler in logging.getLogger().handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def test_writes_to_file_and_console(capsys, log_file):
    logging.getLogger("bdbot").info("config loaded")
    assert "config loaded" in read(log_file)
    assert "config loaded" in capsys.readouterr().err


def test_hides_secrets_in_message_and_args__NFR_SEC_01(capsys, log_file):
    log = logging.getLogger("bdbot")
    log.info("token is %s", TOKEN)
    log.warning(f"url https://api.telegram.org/bot{TOKEN}/getUpdates key={KEY}")
    text = read(log_file) + capsys.readouterr().err
    assert TOKEN not in text and KEY not in text
    assert MASK in text


def test_hides_secrets_in_exceptions__NFR_SEC_01(capsys, log_file):
    try:
        raise RuntimeError(f"bad key {KEY}")
    except RuntimeError:
        logging.getLogger("bdbot").exception("failed")
    text = read(log_file) + capsys.readouterr().err
    assert "RuntimeError" in text
    assert KEY not in text


def test_url_logging_libraries_are_quiet(log_file):
    assert logging.getLogger("httpx").level == logging.WARNING


def test_second_setup_replaces_own_handlers(tmp_path, log_file):
    setup_logging([TOKEN], tmp_path / "again.log")
    ours = [h for h in logging.getLogger().handlers if getattr(h, "bdbot", False)]
    assert len(ours) == 2


def test_main_stops_with_clear_message_when_config_missing(monkeypatch, capsys):
    import bot.main as main_mod
    from config import ConfigError

    def fail():
        raise ConfigError("Missing in .env: TELEGRAM_BOT_TOKEN.")

    monkeypatch.setattr(main_mod, "load_config", fail)
    assert main_mod.main() == 1
    assert "BDBot cannot start: Missing in .env: TELEGRAM_BOT_TOKEN." in capsys.readouterr().err


def test_main_logs_config_loaded__TR_13(monkeypatch, tmp_path):
    import bot.main as main_mod
    from config import Config

    cfg = Config(
        telegram_bot_token=TOKEN,
        anthropic_api_key=KEY,
        token_encryption_key="k",
        allowlist_telegram_ids=(111,),
        mail_provider="gmail",
    )
    monkeypatch.setattr(main_mod, "load_config", lambda: cfg)
    monkeypatch.setattr(main_mod, "DATA_DIR", tmp_path)
    # Stage 2: main() builds the bot and polls Telegram; stub both (no network).
    monkeypatch.setattr(main_mod, "build_app", lambda cfg, db: MagicMock())
    try:
        assert main_mod.main() == 0
        text = read(tmp_path / "bdbot.log")
        assert "config loaded" in text
        assert TOKEN not in text
    finally:
        remove_bdbot_handlers()
