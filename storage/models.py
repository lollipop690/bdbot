"""Plain records returned by tools/data.py. Rows are read-only snapshots."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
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
    pending: dict = field(default_factory=dict)  # a choice waiting for a button or text


@dataclass(frozen=True)
class Mailbox:
    provider: str
    address: str
    state: str  # connected, disconnected, rejected
    checked_at: str
    notified: bool


@dataclass(frozen=True)
class Email:
    id: int
    project_id: int
    kind: str  # outreach, reminder, thank_you, answer
    version: int
    to: list[str]
    cc: list[str]
    subject: str
    body: str
    status: str  # draft, sent, discarded
    mail_message_id: str | None
    conversation_id: str | None  # mail thread ID
    based_on: dict
    created_at: str
    sent_at: str | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Email:
        return cls(
            id=row["id"],
            project_id=row["project_id"],
            kind=row["kind"],
            version=row["version"],
            to=json.loads(row["to_json"]),
            cc=json.loads(row["cc_json"]),
            subject=row["subject"],
            body=row["body"],
            status=row["status"],
            mail_message_id=row["mail_message_id"],
            conversation_id=row["conversation_id"],
            based_on=json.loads(row["based_on"] or "{}"),
            created_at=row["created_at"],
            sent_at=row["sent_at"],
        )


@dataclass(frozen=True)
class Reply:
    """A message found by the reply check (FR-TRK-02)."""

    id: int
    project_id: int
    message_id: str
    thread_id: str
    kind: str  # reply, bounce
    same_thread: bool
    number: int  # Reply 1, 2, ...
    sender: str
    subject: str
    body: str
    received_at: str  # the sender's clock
    found_at: str  # our clock
    notified_at: str | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Reply:
        return cls(**{**dict(row), "same_thread": bool(row["same_thread"])})


@dataclass(frozen=True)
class Contact:
    id: int
    project_id: int
    name: str
    role: str | None
    email: str | None  # only if published (FR-CON-06)
    linkedin_url: str | None
    source_url: str
    created_at: str


@dataclass(frozen=True)
class SendRecord:
    """One send_log row with the sender's name (FR-ACC-03)."""

    email_id: int
    sent_by: int
    sent_by_name: str
    to: list[str]
    cc: list[str]
    subject: str
    sent_at: str
