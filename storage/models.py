"""Plain records returned by tools/data.py. Rows are read-only snapshots."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Project:
    id: int
    name: str
    owner_id: int
    owner_name: str
    company: str | None
    company_key: str | None
    is_duplicate: bool
    stage: str
    cancelled_at_stage: str | None
    thread_state: str
    status: str
    portfolios: list[str]
    to: list[str]
    cc: list[str]
    conversation_id: str | None
    last_email_at: str | None
    reminder_count: int
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Project:
        return cls(
            id=row["id"],
            name=row["name"],
            owner_id=row["owner_id"],
            owner_name=row["owner_name"],
            company=row["company"],
            company_key=row["company_key"],
            is_duplicate=bool(row["is_duplicate"]),
            stage=row["stage"],
            cancelled_at_stage=row["cancelled_at_stage"],
            thread_state=row["thread_state"],
            status=row["status"],
            portfolios=json.loads(row["portfolios"]),
            to=json.loads(row["to_json"]),
            cc=json.loads(row["cc_json"]),
            conversation_id=row["conversation_id"],
            last_email_at=row["last_email_at"],
            reminder_count=row["reminder_count"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass(frozen=True)
class StageOutput:
    id: int
    project_id: int
    kind: str
    version: int
    content: Any  # decoded JSON
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> StageOutput:
        return cls(
            id=row["id"],
            project_id=row["project_id"],
            kind=row["kind"],
            version=row["version"],
            content=json.loads(row["content"]),
            created_at=row["created_at"],
        )


@dataclass(frozen=True)
class ChatState:
    chat_id: int
    project_id: int | None
    awaiting: str | None
    updated_at: str


@dataclass(frozen=True)
class Mailbox:
    provider: str
    address: str
    state: str  # connected, disconnected, rejected
    checked_at: str
    notified: bool
