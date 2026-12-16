"""Project database access. All SQL for the bot lives here (and in storage/).

Every function takes an open connection from storage.db.connect() and uses
parameterised queries only. Writes commit before returning.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from typing import Any

from storage.db import now_utc
from storage.models import ChatState, Mailbox, Project, StageOutput

# Stage output types (Data requirements: stage_output).
OUTPUT_KINDS = ("search_round", "profile", "ranking", "brief", "email_draft", "deck")

MAX_PROJECT_NAME = 100  # keeps replies and /status lines short

# Words dropped from the end of a company name before comparing (FR-DUP-01).
COMPANY_SUFFIXES = frozenset(
    {"pte", "ltd", "limited", "inc", "corp", "singapore", "sg", "group", "holdings"}
)
_NOT_WORD = re.compile(r"[^\w\s]|_")

_PROJECT_SELECT = (
    "SELECT p.*, u.name AS owner_name FROM outreach_project p "
    "JOIN user u ON u.telegram_id = p.owner_id"
)


# --- Users and projects (FR-MENU-02, FR-MENU-04, FR-MENU-06) ---


def ensure_user(conn: sqlite3.Connection, telegram_id: int, name: str) -> None:
    """Add the user, or update their name if Telegram shows a new one."""
    with conn:
        conn.execute(
            "INSERT INTO user (telegram_id, name, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(telegram_id) DO UPDATE SET name = excluded.name",
            (telegram_id, name, now_utc()),
        )


def create_project(
    conn: sqlite3.Connection, name: str, owner_id: int, owner_name: str
) -> Project:
    """Create a project at stage draft. Names are not checked for duplicates (FR-MENU-02)."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("project name is empty")
    if len(name) > MAX_PROJECT_NAME:
        raise ValueError(f"project name is longer than {MAX_PROJECT_NAME} characters")
    ensure_user(conn, owner_id, owner_name)
    now = now_utc()
    with conn:
        cur = conn.execute(
            "INSERT INTO outreach_project (name, owner_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (name, owner_id, now, now),
        )
    return _must_get(conn, cur.lastrowid)


def get_project(conn: sqlite3.Connection, project_id: int) -> Project | None:
    row = conn.execute(f"{_PROJECT_SELECT} WHERE p.id = ?", (project_id,)).fetchone()
    return Project.from_row(row) if row else None


def _must_get(conn: sqlite3.Connection, project_id: int) -> Project:
    project = get_project(conn, project_id)
    if project is None:
        raise LookupError(f"no project {project_id}")
    return project


def list_projects(
    conn: sqlite3.Connection, owner_id: int | None = None, limit: int | None = None
) -> list[Project]:
    """Projects, newest first; only `owner_id`'s when given. No limit by default (NFR-SCAL-02)."""
    sql, params = _PROJECT_SELECT, []
    if owner_id is not None:
        sql += " WHERE p.owner_id = ?"
        params.append(owner_id)
    sql += " ORDER BY p.id DESC"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
    return [Project.from_row(r) for r in conn.execute(sql, params).fetchall()]


# --- Duplicate check (FR-DUP-01, FR-DUP-03) ---


def company_key(company: str) -> str:
    """Normalised company name: "GXS Bank Pte. Ltd." -> "gxs bank".

    Lowercase, punctuation removed, spaces collapsed, then suffix words dropped from the
    end only (so "Singapore Airlines" stays whole). A name made only of suffixes is kept.
    """
    words = _NOT_WORD.sub(" ", company.casefold()).split()
    while len(words) > 1 and words[-1] in COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


def find_duplicates(
    conn: sqlite3.Connection, company: str, exclude_project_id: int | None = None
) -> list[Project]:
    """Every earlier project with the same company, cancelled ones included (FR-DUP-01).

    All owners are checked. Newest first; `exclude_project_id` leaves out the current one.
    """
    key = company_key(company)
    if not key:
        return []
    rows = conn.execute(
        f"{_PROJECT_SELECT} WHERE p.company_key = ? AND p.id != ? ORDER BY p.id DESC",
        (key, exclude_project_id if exclude_project_id is not None else -1),
    ).fetchall()
    return [Project.from_row(r) for r in rows]


def set_company(
    conn: sqlite3.Connection,
    project_id: int,
    company: str,
    duplicate_of: Iterable[int] = (),
) -> Project:
    """Link the company to the project.

    `duplicate_of`: earlier projects with the same company, when the user chose Proceed
    anyway; the project gets the duplicate flag and links to them (FR-DUP-03).

    FR-NAV-03: if the project already had a different company, everything saved after
    stage 1 is deleted in the same transaction (profile, ranking, brief, unsent email
    drafts, deck, contacts) and To/CC are cleared. This is the only place saved outputs
    are ever deleted. Search rounds (stage 1) are kept.
    """
    company = " ".join(company.split())
    if not company:
        raise ValueError("company name is empty")
    key = company_key(company)
    linked = sorted(set(duplicate_of) - {project_id})
    with conn:
        row = conn.execute(
            "SELECT company_key FROM outreach_project WHERE id = ?", (project_id,)
        ).fetchone()
        if row is None:
            raise LookupError(f"no project {project_id}")
        if row["company_key"] is not None and row["company_key"] != key:
            _delete_company_outputs(conn, project_id)
        conn.execute(
            "UPDATE outreach_project SET company = ?, company_key = ?, is_duplicate = ?, "
            "updated_at = ? WHERE id = ?",
            (company, key, int(bool(linked)), now_utc(), project_id),
        )
        conn.execute("DELETE FROM duplicate_link WHERE project_id = ?", (project_id,))
        conn.executemany(
            "INSERT INTO duplicate_link (project_id, linked_project_id) VALUES (?, ?)",
            [(project_id, other) for other in linked],
        )
    return _must_get(conn, project_id)


def _delete_company_outputs(conn: sqlite3.Connection, project_id: int) -> None:
    """Remove the old company's later outputs (FR-NAV-03). Caller holds the transaction.

    Sent emails are never deleted (blocked in SQL); Back is locked once one is sent.
    """
    conn.execute(
        "DELETE FROM stage_output WHERE project_id = ? AND kind != 'search_round'", (project_id,)
    )
    conn.execute("DELETE FROM email WHERE project_id = ? AND status != 'sent'", (project_id,))
    conn.execute("DELETE FROM contact WHERE project_id = ?", (project_id,))
    conn.execute(
        "UPDATE outreach_project SET to_json = '[]', cc_json = '[]' WHERE id = ?", (project_id,)
    )


def linked_projects(conn: sqlite3.Connection, project_id: int) -> list[Project]:
    """The earlier projects a duplicate project is linked to (FR-DUP-03)."""
    rows = conn.execute(
        f"{_PROJECT_SELECT} JOIN duplicate_link d ON d.linked_project_id = p.id "
        "WHERE d.project_id = ? ORDER BY p.id",
        (project_id,),
    ).fetchall()
    return [Project.from_row(r) for r in rows]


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


# --- Insert-only logs: rows are never changed or deleted (enforced by SQL triggers) ---


def log_send(
    conn: sqlite3.Connection,
    email_id: int,
    project_id: int,
    sent_by: int,
    to: list[str],
    cc: list[str],
    subject: str,
) -> int:
    """Record one sent email (FR-ACC-03). Returns the log row ID."""
    with conn:
        cur = conn.execute(
            "INSERT INTO send_log (email_id, project_id, sent_by, to_json, cc_json, subject, "
            "sent_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (email_id, project_id, sent_by, json.dumps(to), json.dumps(cc), subject, now_utc()),
        )
    return cur.lastrowid


def log_usage(
    conn: sqlite3.Connection,
    *,
    agent: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    project_id: int | None = None,
    cost_usd: float | None = None,
    duration_ms: int | None = None,
) -> int:
    """Record one AI call with its provider, model and token use. Returns the log row ID."""
    with conn:
        cur = conn.execute(
            "INSERT INTO usage_log (project_id, agent, provider, model, input_tokens, "
            "output_tokens, cost_usd, duration_ms, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                agent,
                provider,
                model,
                input_tokens,
                output_tokens,
                cost_usd,
                duration_ms,
                now_utc(),
            ),
        )
    return cur.lastrowid


# --- Chat state: open project and awaited text, kept across restarts ---


def get_chat_state(conn: sqlite3.Connection, chat_id: int) -> ChatState | None:
    row = conn.execute("SELECT * FROM chat_state WHERE chat_id = ?", (chat_id,)).fetchone()
    if row is None:
        return None
    return ChatState(row["chat_id"], row["project_id"], row["awaiting"], row["updated_at"])


def set_chat_state(
    conn: sqlite3.Connection, chat_id: int, project_id: int | None, awaiting: str | None
) -> None:
    with conn:
        conn.execute(
            "INSERT INTO chat_state (chat_id, project_id, awaiting, updated_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(chat_id) DO UPDATE SET "
            "project_id = excluded.project_id, awaiting = excluded.awaiting, "
            "updated_at = excluded.updated_at",
            (chat_id, project_id, awaiting, now_utc()),
        )


# --- Mail threads per project (FR-GML-06, FR-GML-07, FR-GML-08) ---


def add_thread(conn: sqlite3.Connection, project_id: int, thread_id: str, how: str) -> None:
    """Link a thread to the project: 'sent' (our email) or 'linked' (separate email).

    Linking a thread again keeps its row as it is, so Not related stays in force.
    """
    if how not in ("sent", "linked"):
        raise ValueError(f"unknown thread source: {how!r}")
    with conn:
        conn.execute(
            "INSERT INTO project_thread (project_id, thread_id, added_how, added_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(project_id, thread_id) DO NOTHING",
            (project_id, thread_id, how, now_utc()),
        )


def list_threads(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """The project's linked threads, oldest first (the outreach thread comes first)."""
    rows = conn.execute(
        "SELECT thread_id FROM project_thread WHERE project_id = ? AND unlinked = 0 "
        "ORDER BY added_at, rowid",
        (project_id,),
    ).fetchall()
    return [r[0] for r in rows]


def unlinked_threads(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """Threads marked Not related: never reported again (FR-GML-07)."""
    rows = conn.execute(
        "SELECT thread_id FROM project_thread WHERE project_id = ? AND unlinked = 1",
        (project_id,),
    ).fetchall()
    return [r[0] for r in rows]


def unlink_thread(conn: sqlite3.Connection, project_id: int, thread_id: str) -> None:
    """Not related: stop tracking a separate email's thread (FR-GML-07)."""
    with conn:
        cur = conn.execute(
            "UPDATE project_thread SET unlinked = 1 WHERE project_id = ? AND thread_id = ?",
            (project_id, thread_id),
        )
        if cur.rowcount == 0:
            conn.execute(
                "INSERT INTO project_thread (project_id, thread_id, added_how, added_at, "
                "unlinked) VALUES (?, ?, 'linked', ?, 1)",
                (project_id, thread_id, now_utc()),
            )


def record_seen(
    conn: sqlite3.Connection, message_id: str, project_id: int, thread_id: str, received_at: str
) -> bool:
    """Remember a reported message. True if it is new (report it), False if seen before."""
    with conn:
        cur = conn.execute(
            "INSERT INTO seen_message (message_id, project_id, thread_id, received_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(message_id) DO NOTHING",
            (message_id, project_id, thread_id, received_at),
        )
    return cur.rowcount == 1


def latest_reply_thread(conn: sqlite3.Connection, project_id: int) -> str | None:
    """The thread of the company's latest reply, among linked threads."""
    row = conn.execute(
        "SELECT s.thread_id FROM seen_message s JOIN project_thread t "
        "ON t.project_id = s.project_id AND t.thread_id = s.thread_id AND t.unlinked = 0 "
        "WHERE s.project_id = ? ORDER BY s.received_at DESC, s.rowid DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    return row[0] if row else None


def last_sent_thread(conn: sqlite3.Connection, project_id: int) -> str | None:
    """The thread of the club's last sent email."""
    row = conn.execute(
        "SELECT conversation_id FROM email WHERE project_id = ? AND status = 'sent' "
        "AND conversation_id IS NOT NULL ORDER BY sent_at DESC, id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    return row[0] if row else None


def followup_thread(conn: sqlite3.Connection, project_id: int, kind: str) -> str | None:
    """Where a follow-up goes (FR-GML-08): one thread only, never several.

    answer, thank_you: the thread of the company's latest reply.
    reminder: the thread of the club's last email.
    Falls back to the club's last email, then to the first linked thread.
    """
    if kind not in ("answer", "thank_you", "reminder"):
        raise ValueError(f"not a follow-up kind: {kind!r}")
    thread = latest_reply_thread(conn, project_id) if kind != "reminder" else None
    thread = thread or last_sent_thread(conn, project_id)
    if thread is None:
        threads = list_threads(conn, project_id)
        thread = threads[0] if threads else None
    return thread


# --- Mailbox connection state (FR-GML-01, FR-GML-03, FR-GML-04); no secrets here ---


def get_mailbox(conn: sqlite3.Connection) -> Mailbox | None:
    row = conn.execute("SELECT * FROM mailbox WHERE id = 1").fetchone()
    if row is None:
        return None
    return Mailbox(
        row["provider"], row["address"], row["state"], row["checked_at"], bool(row["notified"])
    )


def set_mailbox(
    conn: sqlite3.Connection, provider: str, address: str, state: str, notified: bool = False
) -> Mailbox:
    with conn:
        conn.execute(
            "INSERT INTO mailbox (id, provider, address, state, checked_at, notified) "
            "VALUES (1, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET provider = excluded.provider, "
            "address = excluded.address, state = excluded.state, "
            "checked_at = excluded.checked_at, notified = excluded.notified",
            (provider, address, state, now_utc(), int(notified)),
        )
    mailbox = get_mailbox(conn)
    if mailbox is None:
        raise RuntimeError("mailbox state was not saved")
    return mailbox
