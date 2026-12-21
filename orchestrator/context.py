"""Everything one button press or text message needs, passed to every flow step."""

from __future__ import annotations

import sqlite3
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config
from config import Config
from storage.models import ChatState
from tools import data
from tools.mail import MailBackend


@dataclass
class Ctx:
    conn: sqlite3.Connection
    cfg: Config
    agents: Any  # SampleAgents now; the real agents in Stage 6 (same methods)
    chat_id: int
    user_id: int
    user_name: str
    mail_factory: Callable[[Config], MailBackend]
    say: Callable[[str], Awaitable[None]]  # a quick message before a slow step (NFR-PERF-01)
    state: ChatState | None = None
    pending: dict = field(default_factory=dict)
    data_dir: Path = field(default_factory=lambda: config.DATA_DIR)  # briefs/, decks/ (TR-15)

    def load_state(self) -> None:
        self.state = data.get_chat_state(self.conn, self.chat_id)
        self.pending = dict(self.state.pending) if self.state else {}

    @property
    def awaiting(self) -> str | None:
        return self.state.awaiting if self.state else None

    @property
    def open_project_id(self) -> int | None:
        return self.state.project_id if self.state else None

    def open(self, project_id: int | None) -> None:
        """Make `project_id` the open project; forget any awaited text or pending choice."""
        data.set_chat_state(self.conn, self.chat_id, project_id, None)
        self.load_state()

    def await_text(self, project_id: int | None, kind: str, pending: dict | None = None) -> None:
        """Wait for a text message of `kind` for the project (kept across restarts)."""
        data.set_chat_state(self.conn, self.chat_id, project_id, kind, pending)
        self.load_state()

    def set_pending(self, project_id: int, pending: dict) -> None:
        """Remember a choice that waits for a button (e.g. the company before a warning)."""
        data.set_chat_state(self.conn, self.chat_id, project_id, None, pending)
        self.load_state()
