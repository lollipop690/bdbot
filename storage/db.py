"""SQLite connection and migrations (TR-08).

connect() opens the database, turns on WAL and foreign keys, and applies any
migration in storage/migrations/ that is newer than schema_version. Each
migration runs in one transaction: it applies fully or not at all.
Never edit an applied migration; add a new numbered file.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

log = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


def now_utc() -> str:
    """Current time as UTC ISO 8601 text (shown in Asia/Singapore by the bot)."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def migration_files(folder: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    """Numbered migration files in order. Raises ValueError on a bad name or a repeated number."""
    found: dict[int, Path] = {}
    for path in sorted(folder.glob("*.sql")):
        match = _NAME.match(path.name)
        if not match:
            raise ValueError(f"migration name must look like 001_name.sql: {path.name}")
        number = int(match.group(1))
        if number in found:
            raise ValueError(f"two migrations share number {number:03d}")
        found[number] = path
    return sorted(found.items())


def schema_version(conn: sqlite3.Connection) -> int:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return row[0] or 0


def migrate(conn: sqlite3.Connection, folder: Path = MIGRATIONS_DIR) -> int:
    """Apply new migrations in order. Returns the schema version afterwards."""
    current = schema_version(conn)
    for number, path in migration_files(folder):
        if number <= current:
            continue
        sql = path.read_text(encoding="utf-8")
        # executescript commits first; BEGIN ... COMMIT makes the file atomic.
        try:
            conn.executescript(
                f"BEGIN;\n{sql}\nINSERT INTO schema_version (version) VALUES ({number});\nCOMMIT;"
            )
        except sqlite3.Error:
            if conn.in_transaction:
                conn.rollback()
            raise
        log.info("applied migration %s", path.name)
        current = number
    return current


def connect(path: Path | str, folder: Path = MIGRATIONS_DIR) -> sqlite3.Connection:
    """Open the database at `path` (created if missing) and bring its schema up to date."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    # One connection, used only from the bot's event loop thread.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    migrate(conn, folder)
    return conn
