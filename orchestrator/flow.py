"""Project flow: the business rules behind each button and text reply.

Stage 3 has the first steps only: New outreach project -> type a name -> project
saved (FR-MENU-02), and the project list for /status (FR-MENU-06). Choosing a
company and the AI stages come in Stage 5.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from storage.db import connect
from storage.models import Project
from tools import data

AWAIT_PROJECT_NAME = "project_name"
MAX_NAME = data.MAX_PROJECT_NAME


def open_database(path: Path) -> sqlite3.Connection:
    """Open the project database and apply new migrations (called once at start-up)."""
    return connect(path)


@dataclass(frozen=True)
class TextResult:
    """What happened to a text message: `kind` is "created", "name_too_long" or "not_waiting"."""

    kind: str
    project: Project | None = None


def reset_chat(conn: sqlite3.Connection, chat_id: int) -> None:
    """Forget any awaited text (e.g. /start opens a fresh menu)."""
    state = data.get_chat_state(conn, chat_id)
    if state is not None and state.awaiting is not None:
        data.set_chat_state(conn, chat_id, state.project_id, None)


def begin_new_project(conn: sqlite3.Connection, chat_id: int) -> None:
    """New outreach project pressed: wait for the project name (FR-MENU-02)."""
    state = data.get_chat_state(conn, chat_id)
    data.set_chat_state(conn, chat_id, state.project_id if state else None, AWAIT_PROJECT_NAME)


def handle_text(
    conn: sqlite3.Connection, chat_id: int, user_id: int, user_name: str, text: str
) -> TextResult:
    """Route a plain text message to the step that is waiting for it."""
    state = data.get_chat_state(conn, chat_id)
    if state is None or state.awaiting != AWAIT_PROJECT_NAME or not text.strip():
        return TextResult("not_waiting")
    if len(" ".join(text.split())) > data.MAX_PROJECT_NAME:
        return TextResult("name_too_long")  # still waiting for a name
    # FR-MENU-02: any name, no duplicate check on names.
    project = data.create_project(conn, text, user_id, user_name)
    data.set_chat_state(conn, chat_id, project.id, None)
    return TextResult("created", project)


def projects_for_status(conn: sqlite3.Connection, owner_id: int) -> list[Project]:
    """The user's projects, newest first, for /status (FR-MENU-06)."""
    return data.list_projects(conn, owner_id=owner_id)
