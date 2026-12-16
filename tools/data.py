"""Project database access. All SQL for the bot lives here (and in storage/).

Every function takes an open connection from storage.db.connect() and uses
parameterised queries only. Writes commit before returning.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from storage.db import now_utc
from storage.models import StageOutput

# Stage output types (Data requirements: stage_output).
OUTPUT_KINDS = ("search_round", "profile", "ranking", "brief", "email_draft", "deck")


# --- Stage outputs: every version kept, never overwritten (FR-EML-04, TR-08) ---


def save_output(conn: sqlite3.Connection, project_id: int, kind: str, content: Any) -> StageOutput:
    """Save `content` (JSON-able) as the next version of `kind` for the project."""
    if kind not in OUTPUT_KINDS:
        raise ValueError(f"unknown output kind: {kind!r}")
    with conn:
        # Version = max + 1 in a single statement, so two saves never share a number.
        cur = conn.execute(
            "INSERT INTO stage_output (project_id, kind, version, content, created_at) "
            "SELECT ?, ?, COALESCE(MAX(version), 0) + 1, ?, ? "
            "FROM stage_output WHERE project_id = ? AND kind = ?",
            (project_id, kind, json.dumps(content), now_utc(), project_id, kind),
        )
    row = conn.execute("SELECT * FROM stage_output WHERE id = ?", (cur.lastrowid,)).fetchone()
    return StageOutput.from_row(row)


def latest_output(conn: sqlite3.Connection, project_id: int, kind: str) -> StageOutput | None:
    """The newest version of `kind` for the project, or None."""
    row = conn.execute(
        "SELECT * FROM stage_output WHERE project_id = ? AND kind = ? "
        "ORDER BY version DESC LIMIT 1",
        (project_id, kind),
    ).fetchone()
    return StageOutput.from_row(row) if row else None


def output_versions(conn: sqlite3.Connection, project_id: int, kind: str) -> list[StageOutput]:
    """Every version of `kind` for the project, oldest first."""
    rows = conn.execute(
        "SELECT * FROM stage_output WHERE project_id = ? AND kind = ? ORDER BY version",
        (project_id, kind),
    ).fetchall()
    return [StageOutput.from_row(r) for r in rows]
