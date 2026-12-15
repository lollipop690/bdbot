"""Logging to the console and data/bdbot.log, with secret values hidden.

Secret values never reach a log line (NFR-SEC-01): every record passes through
RedactSecrets, which replaces any known secret with "***".

The filter sits on our two handlers, not on loggers, because logger filters do not
run for records passed up from child loggers. Any handler added later must also get
RedactSecrets, or it will log secrets.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterable
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
MASK = "***"

# Libraries that log request URLs (the Telegram URL contains the bot token).
NOISY_LOGGERS = ("httpx", "httpcore", "urllib3", "telegram.ext.Updater")


class RedactSecrets(logging.Filter):
    """Replace secret values in the formatted message and in exception text."""

    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__()
        # Longest first, so a secret that contains another is fully masked.
        self.secrets = sorted({s for s in secrets if s}, key=len, reverse=True)

    def redact(self, text: str) -> str:
        for secret in self.secrets:
            text = text.replace(secret, MASK)
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        record.msg = self.redact(message)
        record.args = None
        if record.exc_text:
            record.exc_text = self.redact(record.exc_text)
        if record.stack_info:
            record.stack_info = self.redact(record.stack_info)
        return True


class StderrHandler(logging.StreamHandler):
    """Console handler that always writes to the current sys.stderr."""

    @property
    def stream(self):
        return sys.stderr

    @stream.setter
    def stream(self, value) -> None:
        pass


def setup_logging(
    secrets: Iterable[str],
    log_file: Path,
    level: str = "INFO",
    max_bytes: int = 5_000_000,
    backups: int = 3,
) -> None:
    """Send logs to the console and to `log_file`, hiding `secrets`."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    redact = RedactSecrets(secrets)
    formatter = logging.Formatter(FORMAT)

    console = StderrHandler()
    file = RotatingFileHandler(log_file, maxBytes=max_bytes, backupCount=backups, encoding="utf-8")
    for handler in (console, file):
        handler.setFormatter(formatter)
        handler.addFilter(redact)
        handler.bdbot = True  # marks handlers this module owns

    root = logging.getLogger()
    for old in list(root.handlers):
        if getattr(old, "bdbot", False):  # replace only our own handlers on a second call
            root.removeHandler(old)
            old.close()
    root.setLevel(level)
    root.addHandler(console)
    root.addHandler(file)

    for name in NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
