"""Load settings from .env and stop with a clear message if any are missing.

Secrets live only in environment variables, never in code (NFR-SEC-01).
Error messages name the missing or wrong settings but never print their values.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
RUNTIME_DIR = ROOT / "runtime"
MATERIALS_DIR = ROOT / "club_materials"  # TR-09: the club's own files

REQUIRED = (
    "TELEGRAM_BOT_TOKEN",
    "ANTHROPIC_API_KEY",
    "TOKEN_ENCRYPTION_KEY",
    "ALLOWLIST_TELEGRAM_IDS",
    "MAIL_PROVIDER",
)

# Only the chosen mail provider's settings are required.
MAIL_SETTINGS = {
    "gmail": ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD"),  # TR-17: SMTP + IMAP with an app password
    "outlook": ("MS_CLIENT_ID", "MS_TENANT_ID"),
}

MODEL_PROVIDERS = ("claude",)

# TR-04: model IDs are set in config, with these defaults.
DEFAULTS = {
    "MODEL_PROVIDER": "claude",
    "MODEL_MAIN": "claude-sonnet-5-5",
    "MODEL_FAST": "claude-haiku-5-5",
    "VOYAGE_MODEL": "voyage-4",  # TR-09: embeddings for the club files
    "AGENT_MAX_TURNS": "20",
    "REPLY_CHECK_SECONDS": "900",  # FR-TRK-01: every 15 minutes
    "LOG_LEVEL": "INFO",
}

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

_EMAIL = re.compile(r"^[^@\s,]+@[^@\s,]+\.[^@\s,]+$")


class ConfigError(Exception):
    """A setting is missing or wrong. The message says what to fix."""


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str = field(repr=False)
    anthropic_api_key: str = field(repr=False)
    token_encryption_key: str = field(repr=False)
    allowlist_telegram_ids: tuple[int, ...]
    mail_provider: str
    gmail_address: str | None = None
    gmail_app_password: str | None = field(default=None, repr=False)  # NFR-SEC-05
    # FR-GML-05: while not empty, mail may go only to these addresses (lowercase).
    gmail_test_recipients: tuple[str, ...] = ()
    ms_client_id: str | None = field(default=None, repr=False)
    ms_tenant_id: str | None = field(default=None, repr=False)
    voyage_api_key: str | None = field(default=None, repr=False)  # optional (FR-KB-04)
    voyage_model: str = DEFAULTS["VOYAGE_MODEL"]
    model_provider: str = DEFAULTS["MODEL_PROVIDER"]
    model_main: str = DEFAULTS["MODEL_MAIN"]
    model_fast: str = DEFAULTS["MODEL_FAST"]
    agent_max_turns: int = int(DEFAULTS["AGENT_MAX_TURNS"])
    reply_check_seconds: int = int(DEFAULTS["REPLY_CHECK_SECONDS"])
    log_level: str = DEFAULTS["LOG_LEVEL"]

    @property
    def owner_chat_id(self) -> int:
        """The owner is the first allowlisted ID (in a private chat, user ID = chat ID)."""
        return self.allowlist_telegram_ids[0]

    def secret_values(self) -> list[str]:
        """Values that must never appear in logs."""
        values = [
            self.telegram_bot_token,
            self.anthropic_api_key,
            self.token_encryption_key,
            self.gmail_app_password,
            self.voyage_api_key,
        ]
        return [v for v in values if v]


def _parse_ids(raw: str) -> tuple[int, ...]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    try:
        ids = tuple(int(p) for p in parts)
    except ValueError:
        raise ConfigError(
            "ALLOWLIST_TELEGRAM_IDS must be Telegram user IDs (numbers), comma-separated."
        ) from None
    if not ids:
        raise ConfigError("ALLOWLIST_TELEGRAM_IDS needs at least one Telegram user ID.")
    if any(i <= 0 for i in ids):
        # Negative IDs are group chats; only people may be allowlisted (FR-ACC-01).
        raise ConfigError("ALLOWLIST_TELEGRAM_IDS must be user IDs (more than 0), not group IDs.")
    return tuple(dict.fromkeys(ids))  # drop duplicates, keep order


def _parse_addresses(raw: str) -> tuple[str, ...]:
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    bad = [p for p in parts if not _EMAIL.match(p)]
    if bad:
        raise ConfigError(
            "GMAIL_TEST_RECIPIENTS must be email addresses, comma-separated. "
            f"Not an email address: {', '.join(bad)}"
        )
    return tuple(dict.fromkeys(parts))


def _positive_int(name: str, raw: str) -> int:
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number.") from None
    if value <= 0:
        raise ConfigError(f"{name} must be more than 0.")
    return value


def load_config(env: Mapping[str, str] | None = None, env_file: Path | None = None) -> Config:
    """Read settings from `env` (default: os.environ after loading .env).

    Raises ConfigError listing every missing setting at once.
    """
    if env is None:
        load_dotenv(env_file or ROOT / ".env", override=False)
        env = os.environ

    def get(name: str) -> str:
        return (env.get(name) or "").strip()

    missing = [name for name in REQUIRED if not get(name)]

    mail_provider = get("MAIL_PROVIDER").lower()
    if mail_provider and mail_provider not in MAIL_SETTINGS:
        raise ConfigError(
            f"MAIL_PROVIDER must be one of: {', '.join(MAIL_SETTINGS)}. Fix it in .env."
        )
    if mail_provider:
        missing += [name for name in MAIL_SETTINGS[mail_provider] if not get(name)]

    if missing:
        raise ConfigError(
            "Missing in .env: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill them in."
        )

    if mail_provider == "gmail" and not _EMAIL.match(get("GMAIL_ADDRESS")):
        raise ConfigError("GMAIL_ADDRESS must be the Gmail address the bot sends from.")

    key = get("TOKEN_ENCRYPTION_KEY")
    try:
        Fernet(key.encode())
    except (ValueError, TypeError):
        raise ConfigError(
            "TOKEN_ENCRYPTION_KEY is not a valid key. Create one with the command in .env.example."
        ) from None

    def opt(name: str) -> str:
        return get(name) or DEFAULTS[name]

    model_provider = opt("MODEL_PROVIDER").lower()
    if model_provider not in MODEL_PROVIDERS:
        raise ConfigError(f"MODEL_PROVIDER must be one of: {', '.join(MODEL_PROVIDERS)}.")

    log_level = opt("LOG_LEVEL").upper()
    if log_level not in LOG_LEVELS:
        raise ConfigError(f"LOG_LEVEL must be one of: {', '.join(LOG_LEVELS)}.")

    return Config(
        telegram_bot_token=get("TELEGRAM_BOT_TOKEN"),
        anthropic_api_key=get("ANTHROPIC_API_KEY"),
        token_encryption_key=key,
        allowlist_telegram_ids=_parse_ids(get("ALLOWLIST_TELEGRAM_IDS")),  # FR-ACC-01
        mail_provider=mail_provider,
        gmail_address=get("GMAIL_ADDRESS").lower() or None,
        # Google shows the app password in groups of 4 with spaces; Gmail wants it without.
        gmail_app_password=get("GMAIL_APP_PASSWORD").replace(" ", "") or None,
        gmail_test_recipients=_parse_addresses(get("GMAIL_TEST_RECIPIENTS")),
        ms_client_id=get("MS_CLIENT_ID") or None,
        ms_tenant_id=get("MS_TENANT_ID") or None,
        voyage_api_key=get("VOYAGE_API_KEY") or None,
        voyage_model=opt("VOYAGE_MODEL"),
        model_provider=model_provider,
        model_main=opt("MODEL_MAIN"),
        model_fast=opt("MODEL_FAST"),
        agent_max_turns=_positive_int("AGENT_MAX_TURNS", opt("AGENT_MAX_TURNS")),
        reply_check_seconds=_positive_int("REPLY_CHECK_SECONDS", opt("REPLY_CHECK_SECONDS")),
        log_level=log_level,
    )
