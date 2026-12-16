from unittest.mock import patch

from telegram.ext import Application

from bot import main as bot_main


def test_build_app_keeps_config__TR_01(cfg, db):
    app = bot_main.build_app(cfg, db)
    assert isinstance(app, Application)
    assert app.bot_data["cfg"] is cfg
    assert app.bot_data["db"] is db


def test_main_runs_long_polling__TR_01(cfg, tmp_path):
    with (
        patch.object(bot_main, "load_config", return_value=cfg),
        patch.object(bot_main, "DATA_DIR", tmp_path),
        patch.object(bot_main, "setup_logging"),
        patch.object(Application, "run_polling") as run_polling,
    ):
        assert bot_main.main() == 0
    run_polling.assert_called_once_with(allowed_updates=["message", "callback_query"])
    assert (tmp_path / "bdbot.db").exists()  # TR-08: database created and migrated at start


def test_main_stops_on_missing_config(capsys):
    with patch.object(
        bot_main, "load_config", side_effect=bot_main.ConfigError("Missing in .env: X.")
    ):
        assert bot_main.main() == 1
    assert "Missing in .env: X." in capsys.readouterr().err
