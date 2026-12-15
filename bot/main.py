"""Start BDBot: load config, set up logging, then run the bot.

Stage 1 only loads config and logs "config loaded" (TR-13). The Telegram bot
itself is added in Stage 2; until then the process waits so the container stays up.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading

from config import DATA_DIR, ConfigError, load_config
from log_setup import setup_logging

log = logging.getLogger("bdbot")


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

    # Placeholder until Stage 2 starts Telegram polling.
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    log.info("bot layer not built yet (Stage 2); waiting")
    stop.wait()
    log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
