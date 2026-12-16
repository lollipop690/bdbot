"""Start BDBot: load config, set up logging, then run the Telegram bot.

Local test uses long polling (TR-01); webhooks come with the team rollout.
"""

from __future__ import annotations

import logging
import sys

from telegram import Update
from telegram.ext import Application, TypeHandler

from bot.allowlist import allowlist_guard
from config import DATA_DIR, Config, ConfigError, load_config
from log_setup import setup_logging

log = logging.getLogger("bdbot")


def build_app(cfg: Config) -> Application:
    """Build the Telegram application with every handler registered."""
    app = Application.builder().token(cfg.telegram_bot_token).build()
    app.bot_data["cfg"] = cfg

    # FR-ACC-01, NFR-SEC-02: group -1 runs before every other handler.
    app.add_handler(TypeHandler(Update, allowlist_guard), group=-1)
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

    app = build_app(cfg)
    log.info("bot starting (long polling)")
    # TR-01: long polling. run_polling stops cleanly on SIGINT and SIGTERM (docker stop).
    app.run_polling(allowed_updates=Update.ALL_TYPES)
    log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
