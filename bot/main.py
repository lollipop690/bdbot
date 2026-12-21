"""Start BDBot: load config, set up logging, then run the Telegram bot.

Local test uses long polling (TR-01); webhooks come with the team rollout.
"""

from __future__ import annotations

import logging
import sqlite3
import sys

from telegram import BotCommand, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

from bot.allowlist import allowlist_guard
from bot.errors import on_error
from bot.handlers.account import account_command, setup_command
from bot.handlers.back import back_command
from bot.handlers.callbacks import on_button, on_text
from bot.handlers.cancel import cancel_command
from bot.handlers.start import start_command
from bot.handlers.status import status_command
from bot.handlers.update_status import update_status_command
from config import DATA_DIR, Config, ConfigError, load_config
from log_setup import setup_logging
from orchestrator.ai import make_agents
from orchestrator.flow import open_database
from scheduler.jobs import add_jobs

log = logging.getLogger("bdbot")

ALLOWED_UPDATES = [Update.MESSAGE, Update.CALLBACK_QUERY]

# TR-14: the command menu shown in Telegram, in this order (wording from the workflow doc).
COMMANDS: tuple[tuple[str, str], ...] = (
    ("setup", "Register the bot and connect your mailbox"),
    ("account", "Show the connected mailbox; Reconnect or Disconnect"),
    ("start", "Open the start menu: new or existing outreach project"),
    ("status", "List your projects with stage and status"),
    ("update_status", "Set project status: meeting set, meeting done, partnered, declined"),
    ("back", "Go back to an earlier stage (until the email is sent)"),
    ("cancel", "Cancel the open project (it can be reopened)"),
)


async def post_init(app: Application) -> None:
    """Register the command list in Telegram once the bot has started (TR-14)."""
    try:
        await app.bot.set_my_commands([BotCommand(name, text) for name, text in COMMANDS])
        log.info("commands registered in Telegram")
    except TelegramError:
        # The commands still work when typed; the menu is set again on the next start.
        log.warning("could not register the command menu in Telegram", exc_info=True)


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "I do not know that command. Tap the menu button to see the commands, "
        "or send /start to open the menu."
    )


def build_app(cfg: Config, db: sqlite3.Connection) -> Application:
    """Build the Telegram application with every handler registered."""
    app = Application.builder().token(cfg.telegram_bot_token).post_init(post_init).build()
    app.bot_data["cfg"] = cfg
    app.bot_data["db"] = db  # TR-08: handlers pass it to the orchestrator
    app.bot_data["agents"] = make_agents(cfg, db)  # TR-02, TR-03: the production agents

    # FR-ACC-01, NFR-SEC-02: group -1 runs before every other handler.
    app.add_handler(TypeHandler(Update, allowlist_guard), group=-1)

    # TR-14. /setup and /account connect the Gmail mailbox (FR-GML-01, FR-GML-03).
    app.add_handler(CommandHandler("setup", setup_command))
    app.add_handler(CommandHandler("account", account_command))
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("update_status", update_status_command))
    # "/update status" typed with a space also works.
    app.add_handler(
        MessageHandler(filters.Regex(r"(?i)^/update\s+status\s*$"), update_status_command)
    )
    app.add_handler(CommandHandler("back", back_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))

    app.add_error_handler(on_error)  # NFR-USE-02
    add_jobs(app.job_queue, cfg)  # FR-TRK-01, FR-FUP-01
    return app


def main() -> int:
    try:
        cfg = load_config()
    except ConfigError as err:
        # Logging is not set up yet; the message never contains secret values.
        print(f"BDBot cannot start: {err}", file=sys.stderr)
        return 1

    setup_logging(cfg.secret_values(), DATA_DIR / "bdbot.log", cfg.log_level)
    log.info(
        "config loaded (mail: %s, models: %s / %s, allowlist: %d ID(s))",
        cfg.mail_provider,
        cfg.model_main,
        cfg.model_fast,
        len(cfg.allowlist_telegram_ids),
    )

    db = open_database(DATA_DIR / "bdbot.db")  # applies new migrations
    log.info("database ready")
    try:
        app = build_app(cfg, db)
        log.info("bot starting (long polling)")
        # TR-01: long polling. run_polling stops cleanly on SIGINT and SIGTERM (docker stop).
        # Only messages and button presses: no edited messages, inline queries or polls.
        app.run_polling(allowed_updates=ALLOWED_UPDATES)
    finally:
        db.close()
    log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
