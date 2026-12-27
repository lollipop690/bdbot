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
from storage.models import (
    ChatState,
    Contact,
    Email,
    Mailbox,
    Project,
    Reply,
    SendRecord,
    StageOutput,
)

# Stage output types (Data requirements: stage_output).
OUTPUT_KINDS = ("search_round", "profile", "ranking", "brief", "email_draft", "deck")

MAX_PROJECT_NAME = 100  # keeps replies and /status lines short
MAX_COMPANY_NAME = 100

# The 4 club portfolios (FR-MAT-01).
PORTFOLIOS = ("Projects", "Podcast", "Hackathons", "Learning workshops")
STATUSES = ("none", "meeting_set", "meeting_done", "partnered", "declined")
EMAIL_KINDS = ("outreach", "reminder", "thank_you", "answer")
MAX_REMINDERS = 2  # FR-FUP-02

# FR-CON-02: a plain address check (one @, a dot in the domain, no spaces or separators).
_EMAIL = re.compile(r"^[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[A-Za-z]{2,}$")
# FR-CON-05: only profile links under linkedin.com/in are kept.
_LINKEDIN = re.compile(r"^https://([a-z]{2,3}\.)?linkedin\.com/in/[^/?#\s]+/?$", re.IGNORECASE)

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


def create_project(conn: sqlite3.Connection, name: str, owner_id: int, owner_name: str) -> Project:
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
    and discarded drafts, deck, contacts) and To/CC and the portfolio selection are cleared. This is the only place saved outputs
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
        "UPDATE outreach_project SET to_json = '[]', cc_json = '[]', portfolios = '[]' "
        "WHERE id = ?",
        (project_id,),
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
    stage: str | None = None,
) -> int:
    """Record one AI call with its provider, model, stage and token use (NFR-COST-01,
    NFR-MAINT-01). Returns the log row ID."""
    with conn:
        cur = conn.execute(
            "INSERT INTO usage_log (project_id, agent, provider, model, input_tokens, "
            "output_tokens, cost_usd, duration_ms, stage, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                agent,
                provider,
                model,
                input_tokens,
                output_tokens,
                cost_usd,
                duration_ms,
                stage,
                now_utc(),
            ),
        )
    return cur.lastrowid


# --- Chat state: open project and awaited text, kept across restarts ---


def get_chat_state(conn: sqlite3.Connection, chat_id: int) -> ChatState | None:
    row = conn.execute("SELECT * FROM chat_state WHERE chat_id = ?", (chat_id,)).fetchone()
    if row is None:
        return None
    return ChatState(
        row["chat_id"],
        row["project_id"],
        row["awaiting"],
        row["updated_at"],
        json.loads(row["pending"] or "{}"),
    )


def set_chat_state(
    conn: sqlite3.Connection,
    chat_id: int,
    project_id: int | None,
    awaiting: str | None,
    pending: dict | None = None,
) -> None:
    """Save the open project, the awaited text and any pending choice (None clears it)."""
    with conn:
        conn.execute(
            "INSERT INTO chat_state (chat_id, project_id, awaiting, updated_at, pending) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(chat_id) DO UPDATE SET "
            "project_id = excluded.project_id, awaiting = excluded.awaiting, "
            "updated_at = excluded.updated_at, pending = excluded.pending",
            (chat_id, project_id, awaiting, now_utc(), json.dumps(pending) if pending else None),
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


# --- Replies found by the 15-minute check (FR-TRK-01 to 05) ---


def tracked_projects(conn: sqlite3.Connection) -> list[Project]:
    """Every project whose outreach email was sent, cancelled ones too (FR-TRK-04), the
    latest contacted first."""
    rows = conn.execute(
        f"{_PROJECT_SELECT} WHERE EXISTS (SELECT 1 FROM email e WHERE e.project_id = p.id "
        "AND e.kind = 'outreach' AND e.status = 'sent') ORDER BY p.last_email_at DESC, p.id DESC"
    ).fetchall()
    return [Project.from_row(r) for r in rows]


def silent_projects(conn: sqlite3.Connection, before: str) -> list[Project]:
    """Awaiting a reply since `before` or earlier, not cancelled, with a reminder left
    (FR-FUP-01, FR-FUP-02)."""
    return [
        p
        for p in tracked_projects(conn)
        if p.thread_state == "awaiting_reply"
        and p.stage != "cancelled"
        and p.reminder_count < MAX_REMINDERS
        and p.last_email_at is not None
        and p.last_email_at <= before
    ]


def other_project_threads(conn: sqlite3.Connection, project_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT thread_id FROM project_thread WHERE project_id != ? AND unlinked = 0 "
        "AND thread_id NOT IN (SELECT thread_id FROM project_thread WHERE project_id = ?)",
        (project_id, project_id),
    ).fetchall()
    return [r[0] for r in rows]


def known_message_ids(conn: sqlite3.Connection, project_id: int) -> set[str]:
    """The project's own sent emails and the replies already saved: no need to read again.
    Replies of every project: one message is reported once, for one project only."""
    rows = conn.execute(
        "SELECT message_id FROM reply UNION SELECT mail_message_id FROM email "
        "WHERE project_id = ? AND mail_message_id IS NOT NULL",
        (project_id,),
    ).fetchall()
    return {r[0] for r in rows}


def _refresh_thread_state(conn: sqlite3.Connection, project_id: int) -> None:
    """FR-TRK-03: replied if a linked reply was found after the club's last email, else
    awaiting reply. Uses our clock: the date in an email is the sender's and can be wrong. Never touches the user-set status (FR-STS-03). Caller holds the transaction."""
    conn.execute(
        "UPDATE outreach_project SET thread_state = CASE WHEN EXISTS ("
        "SELECT 1 FROM reply r JOIN project_thread t ON t.project_id = r.project_id "
        "AND t.thread_id = r.thread_id AND t.unlinked = 0 WHERE r.project_id = ? "
        "AND r.kind = 'reply' AND r.found_at >= outreach_project.last_email_at) "
        "THEN 'replied' ELSE 'awaiting_reply' END, updated_at = ? "
        "WHERE id = ? AND thread_state != 'none'",
        (project_id, now_utc(), project_id),
    )


def refresh_thread_state(conn: sqlite3.Connection, project_id: int) -> None:
    with conn:
        _refresh_thread_state(conn, project_id)


def record_reply(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    message_id: str,
    thread_id: str,
    kind: str,
    same_thread: bool,
    sender: str,
    subject: str,
    body: str,
    received_at: str,
) -> bool:
    """Save a message found by the check, once. False if it was saved before.

    A reply links its thread (FR-GML-07), counts for follow-up threads (FR-GML-08) and
    updates the thread state.
    """
    with conn:
        number = 0
        if kind == "reply":
            number = 1 + conn.execute(
                "SELECT COUNT(*) FROM reply r LEFT JOIN project_thread t "
                "ON t.project_id = r.project_id AND t.thread_id = r.thread_id "
                "WHERE r.project_id = ? AND r.kind = 'reply' AND COALESCE(t.unlinked, 0) = 0",
                (project_id,),
            ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO reply (project_id, message_id, thread_id, kind, same_thread, number, "
            "sender, subject, body, received_at, found_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(message_id) DO NOTHING",
            (project_id, message_id, thread_id, kind, int(same_thread), number, sender, subject,
             body, received_at, now_utc()),
        )
        if cur.rowcount == 0:
            return False
        if kind == "reply":
            conn.execute(
                "INSERT INTO seen_message (message_id, project_id, thread_id, received_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(message_id) DO NOTHING",
                (message_id, project_id, thread_id, received_at),
            )
            conn.execute(
                "INSERT INTO project_thread (project_id, thread_id, added_how, added_at) "
                "VALUES (?, ?, 'linked', ?) ON CONFLICT(project_id, thread_id) DO NOTHING",
                (project_id, thread_id, now_utc()),
            )
            _refresh_thread_state(conn, project_id)
    return True


def get_reply(conn: sqlite3.Connection, reply_id: int) -> Reply | None:
    row = conn.execute("SELECT * FROM reply WHERE id = ?", (reply_id,)).fetchone()
    return Reply.from_row(row) if row else None


def list_replies(conn: sqlite3.Connection, project_id: int) -> list[Reply]:
    """The company's replies in linked threads, oldest first (no bounces)."""
    rows = conn.execute(
        "SELECT r.* FROM reply r JOIN project_thread t ON t.project_id = r.project_id "
        "AND t.thread_id = r.thread_id AND t.unlinked = 0 "
        "WHERE r.project_id = ? AND r.kind = 'reply' ORDER BY r.received_at, r.id",
        (project_id,),
    ).fetchall()
    return [Reply.from_row(r) for r in rows]


def unsent_notices(conn: sqlite3.Connection) -> list[Reply]:
    """Messages the owner has not been told about yet, oldest first."""
    rows = conn.execute(
        "SELECT * FROM reply WHERE notified_at IS NULL ORDER BY received_at, id"
    ).fetchall()
    return [Reply.from_row(r) for r in rows]


def mark_notified(conn: sqlite3.Connection, reply_id: int) -> None:
    with conn:
        conn.execute("UPDATE reply SET notified_at = ? WHERE id = ?", (now_utc(), reply_id))


def replied_since(conn: sqlite3.Connection, project_id: int, when: str) -> bool:
    return any(r.found_at >= when for r in list_replies(conn, project_id))


def mark_reminder_failed(conn: sqlite3.Connection, project_id: int) -> None:
    with conn:
        conn.execute(
            "INSERT INTO reminder_failure (project_id, failed_at) VALUES (?, ?) "
            "ON CONFLICT(project_id) DO UPDATE SET failed_at = excluded.failed_at",
            (project_id, now_utc()),
        )


def reminder_failed_since(conn: sqlite3.Connection, project_id: int, when: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM reminder_failure WHERE project_id = ? AND failed_at > ?",
        (project_id, when),
    ).fetchone()
    return row is not None


def reminder_shown(conn: sqlite3.Connection, email_id: int) -> bool:
    row = conn.execute("SELECT 1 FROM reminder_notice WHERE email_id = ?", (email_id,)).fetchone()
    return row is not None


def mark_reminder_shown(conn: sqlite3.Connection, email_id: int) -> None:
    with conn:
        conn.execute(
            "INSERT INTO reminder_notice (email_id, shown_at) VALUES (?, ?) "
            "ON CONFLICT(email_id) DO NOTHING",
            (email_id, now_utc()),
        )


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


# --- Stage moves, Cancel and Reopen (FR-NAV-04, FR-NAV-05) ---


def set_stage(conn: sqlite3.Connection, project_id: int, stage: str) -> Project:
    """Move the project to `stage` (the orchestrator checks the move is allowed)."""
    with conn:
        conn.execute(
            "UPDATE outreach_project SET stage = ?, updated_at = ? WHERE id = ?",
            (stage, now_utc(), project_id),
        )
    return _must_get(conn, project_id)


def cancel_project(conn: sqlite3.Connection, project_id: int) -> Project:
    """Cancel and remember the stage (FR-NAV-04). The project is kept and still counts
    in the duplicate check. Cancelling twice keeps the first saved stage."""
    with conn:
        conn.execute(
            "UPDATE outreach_project SET cancelled_at_stage = stage, stage = 'cancelled', "
            "updated_at = ? WHERE id = ? AND stage != 'cancelled'",
            (now_utc(), project_id),
        )
    return _must_get(conn, project_id)


def reopen_project(conn: sqlite3.Connection, project_id: int) -> Project:
    """Back to the stage it was cancelled at, with its saved outputs (FR-NAV-05)."""
    with conn:
        conn.execute(
            "UPDATE outreach_project SET stage = COALESCE(cancelled_at_stage, 'draft'), "
            "cancelled_at_stage = NULL, updated_at = ? WHERE id = ? AND stage = 'cancelled'",
            (now_utc(), project_id),
        )
    return _must_get(conn, project_id)


# --- Portfolios and recipients (FR-MAT-03, FR-CON-01, FR-CON-02) ---


def set_portfolios(conn: sqlite3.Connection, project_id: int, portfolios: list[str]) -> Project:
    """Save the selected portfolios (0-4 while editing; Approve needs at least one)."""
    chosen = list(dict.fromkeys(portfolios))
    unknown = [p for p in chosen if p not in PORTFOLIOS]
    if unknown:
        raise ValueError(f"unknown portfolio: {unknown}")
    with conn:
        conn.execute(
            "UPDATE outreach_project SET portfolios = ?, updated_at = ? WHERE id = ?",
            (json.dumps(chosen), now_utc(), project_id),
        )
    return _must_get(conn, project_id)


def is_email(address: str) -> bool:
    """FR-CON-02: True for something in email format."""
    return bool(_EMAIL.match(address.strip()))


def split_addresses(text: str) -> list[str]:
    """Addresses typed by the user, separated by commas, semicolons or spaces."""
    return [a for a in re.split(r"[\s,;]+", text.strip()) if a]


def set_recipients(
    conn: sqlite3.Connection, project_id: int, to: list[str], cc: list[str]
) -> Project:
    """Save To and CC. Raises ValueError if any address is not in email format."""
    to = list(dict.fromkeys(a.strip() for a in to))
    cc = [
        a for a in dict.fromkeys(a.strip() for a in cc) if a.lower() not in {t.lower() for t in to}
    ]
    bad = [a for a in [*to, *cc] if not is_email(a)]
    if bad:
        raise ValueError(f"not an email address: {bad}")
    with conn:
        conn.execute(
            "UPDATE outreach_project SET to_json = ?, cc_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(to), json.dumps(cc), now_utc(), project_id),
        )
    return _must_get(conn, project_id)


# --- Contacts: public sources only (FR-CON-03 to 06, NFR-PRIV-01) ---


def clean_linkedin(url: str | None) -> str | None:
    """FR-CON-05: keep a link only if it is a profile under linkedin.com/in."""
    if not url:
        return None
    url = url.strip()
    return url if _LINKEDIN.match(url) else None


def _contact(row: sqlite3.Row) -> Contact:
    return Contact(
        row["id"],
        row["project_id"],
        row["name"],
        row["role"],
        row["email"],
        row["linkedin_url"],
        row["source_url"],
        row["created_at"],
    )


def add_contact(
    conn: sqlite3.Connection,
    project_id: int,
    name: str,
    role: str | None,
    email: str | None,
    linkedin_url: str | None,
    source_url: str,
) -> Contact:
    """Save a publicly listed contact. The same name and source is saved once.

    `email` is kept only if it is in email format (it must be a published address:
    FR-CON-06); LinkedIn links outside linkedin.com/in are dropped (FR-CON-05).
    """
    name = " ".join(name.split())
    if not name or not source_url.strip():
        raise ValueError("a contact needs a name and a source link")
    email = email.strip() if email and is_email(email) else None
    row = conn.execute(
        "SELECT * FROM contact WHERE project_id = ? AND name = ? AND source_url = ?",
        (project_id, name, source_url.strip()),
    ).fetchone()
    if row is not None:
        return _contact(row)
    with conn:
        cur = conn.execute(
            "INSERT INTO contact (project_id, name, role, email, linkedin_url, source_url, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                name,
                role,
                email,
                clean_linkedin(linkedin_url),
                source_url.strip(),
                now_utc(),
            ),
        )
    return _contact(conn.execute("SELECT * FROM contact WHERE id = ?", (cur.lastrowid,)).fetchone())


def list_contacts(conn: sqlite3.Connection, project_id: int) -> list[Contact]:
    rows = conn.execute(
        "SELECT * FROM contact WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    return [_contact(r) for r in rows]


def get_contact(conn: sqlite3.Connection, contact_id: int) -> Contact | None:
    row = conn.execute("SELECT * FROM contact WHERE id = ?", (contact_id,)).fetchone()
    return _contact(row) if row else None


# --- Emails: every draft version kept; sent ones never change (FR-EML-04, FR-ACC-03) ---


def create_email(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    subject: str,
    body: str,
    based_on: dict | None = None,
) -> Email:
    """Save a new draft as the next version of `kind` for the project."""
    if kind not in EMAIL_KINDS:
        raise ValueError(f"unknown email kind: {kind!r}")
    with conn:
        cur = conn.execute(
            "INSERT INTO email (project_id, kind, version, subject, body, based_on, created_at) "
            "SELECT ?, ?, COALESCE(MAX(version), 0) + 1, ?, ?, ?, ? "
            "FROM email WHERE project_id = ? AND kind = ?",
            (
                project_id,
                kind,
                subject,
                body,
                json.dumps(based_on or {}),
                now_utc(),
                project_id,
                kind,
            ),
        )
    return _must_get_email(conn, cur.lastrowid)


def get_email(conn: sqlite3.Connection, email_id: int) -> Email | None:
    row = conn.execute("SELECT * FROM email WHERE id = ?", (email_id,)).fetchone()
    return Email.from_row(row) if row else None


def _must_get_email(conn: sqlite3.Connection, email_id: int) -> Email:
    email = get_email(conn, email_id)
    if email is None:
        raise LookupError(f"no email {email_id}")
    return email


def latest_email(
    conn: sqlite3.Connection, project_id: int, kind: str, status: str | None = None
) -> Email | None:
    """The newest `kind` email for the project, optionally only with `status`."""
    sql = "SELECT * FROM email WHERE project_id = ? AND kind = ?"
    params: list[Any] = [project_id, kind]
    if status is not None:
        sql += " AND status = ?"
        params.append(status)
    row = conn.execute(sql + " ORDER BY version DESC LIMIT 1", params).fetchone()
    return Email.from_row(row) if row else None


def discard_email(conn: sqlite3.Connection, email_id: int) -> Email:
    """Mark an unsent draft as discarded; it is kept (FR-FUP-06). Sent emails cannot change."""
    with conn:
        conn.execute(
            "UPDATE email SET status = 'discarded' WHERE id = ? AND status = 'draft'", (email_id,)
        )
    return _must_get_email(conn, email_id)


def outreach_sent(conn: sqlite3.Connection, project_id: int) -> bool:
    """True once the outreach email is sent: Back is locked from then on (FR-NAV-01)."""
    row = conn.execute(
        "SELECT 1 FROM email WHERE project_id = ? AND kind = 'outreach' AND status = 'sent'",
        (project_id,),
    ).fetchone()
    return row is not None


def sent_emails(conn: sqlite3.Connection, project_id: int) -> list[Email]:
    """The project's sent emails, oldest first."""
    rows = conn.execute(
        "SELECT * FROM email WHERE project_id = ? AND status = 'sent' ORDER BY sent_at, id",
        (project_id,),
    ).fetchall()
    return [Email.from_row(r) for r in rows]


def record_sent(
    conn: sqlite3.Connection,
    email_id: int,
    sent_by: int,
    sent_by_name: str,
    to: list[str],
    cc: list[str],
    message_id: str,
    thread_id: str | None,
    new_stage: str | None = None,
) -> Email:
    """After the mailbox accepted an email, record it in one transaction:

    the email becomes sent (with To, CC and the mail IDs), a send_log row is written
    (FR-ACC-03), its thread is linked to the project (FR-GML-06), the thread state becomes
    awaiting reply (FR-TRK-03), the last email date is set, a reminder adds to the count
    (FR-FUP-02), and the project moves to `new_stage` if given.
    """
    now = now_utc()
    with conn:
        conn.execute(
            "INSERT INTO user (telegram_id, name, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(telegram_id) DO UPDATE SET name = excluded.name",
            (sent_by, sent_by_name, now),
        )
        row = conn.execute(
            "SELECT * FROM email WHERE id = ? AND status = 'draft'", (email_id,)
        ).fetchone()
        if row is None:
            raise LookupError(f"email {email_id} is not an unsent draft")
        project_id, kind = row["project_id"], row["kind"]
        conn.execute(
            "UPDATE email SET status = 'sent', to_json = ?, cc_json = ?, mail_message_id = ?, "
            "conversation_id = ?, sent_at = ? WHERE id = ?",
            (json.dumps(to), json.dumps(cc), message_id, thread_id, now, email_id),
        )
        conn.execute(
            "INSERT INTO send_log (email_id, project_id, sent_by, to_json, cc_json, subject, "
            "sent_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (email_id, project_id, sent_by, json.dumps(to), json.dumps(cc), row["subject"], now),
        )
        if thread_id:
            conn.execute(
                "INSERT INTO project_thread (project_id, thread_id, added_how, added_at) "
                "VALUES (?, ?, 'sent', ?) ON CONFLICT(project_id, thread_id) DO NOTHING",
                (project_id, thread_id, now),
            )
        conn.execute(
            "UPDATE outreach_project SET thread_state = 'awaiting_reply', last_email_at = ?, "
            "conversation_id = COALESCE(conversation_id, ?), "
            "reminder_count = reminder_count + ?, stage = COALESCE(?, stage), updated_at = ? "
            "WHERE id = ?",
            (now, thread_id, 1 if kind == "reminder" else 0, new_stage, now, project_id),
        )
    return _must_get_email(conn, email_id)


def last_send(conn: sqlite3.Connection, project_id: int) -> SendRecord | None:
    """The project's latest send, with the sender's name (FR-ACC-03)."""
    row = conn.execute(
        "SELECT s.*, u.name AS sent_by_name FROM send_log s JOIN user u "
        "ON u.telegram_id = s.sent_by WHERE s.project_id = ? ORDER BY s.sent_at DESC, s.id DESC "
        "LIMIT 1",
        (project_id,),
    ).fetchone()
    if row is None:
        return None
    return SendRecord(
        row["email_id"],
        row["sent_by"],
        row["sent_by_name"],
        json.loads(row["to_json"]),
        json.loads(row["cc_json"]),
        row["subject"],
        row["sent_at"],
    )


def thread_message_ids(
    conn: sqlite3.Connection, project_id: int, thread_id: str | None
) -> list[tuple[str, str, bool]]:
    """Known messages in a thread, oldest first: (message ID, time, from the company).

    With thread_id None: the project's sent emails whose thread is not known yet.
    Used for the reply headers that keep a follow-up in its thread (FR-GML-08).
    """
    if thread_id is None:
        sent = conn.execute(
            "SELECT mail_message_id, sent_at FROM email WHERE project_id = ? AND status = 'sent' "
            "AND conversation_id IS NULL AND mail_message_id IS NOT NULL",
            (project_id,),
        ).fetchall()
        return sorted((r[0], r[1], False) for r in sent)
    sent = conn.execute(
        "SELECT mail_message_id, sent_at FROM email WHERE project_id = ? AND status = 'sent' "
        "AND conversation_id = ? AND mail_message_id IS NOT NULL",
        (project_id, thread_id),
    ).fetchall()
    seen = conn.execute(
        "SELECT message_id, received_at FROM seen_message WHERE project_id = ? AND thread_id = ?",
        (project_id, thread_id),
    ).fetchall()
    found = [(r[0], r[1], False) for r in sent] + [(r[0], r[1], True) for r in seen]
    return sorted(found, key=lambda m: m[1])


# --- Status: set only by /update_status, every change logged (FR-STS-01, NFR-SEC-04) ---


def set_status(
    conn: sqlite3.Connection, project_id: int, status: str, changed_by: int, changed_by_name: str
) -> Project:
    if status not in STATUSES or status == "none":
        raise ValueError(f"unknown status: {status!r}")
    now = now_utc()
    with conn:
        conn.execute(
            "INSERT INTO user (telegram_id, name, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(telegram_id) DO UPDATE SET name = excluded.name",
            (changed_by, changed_by_name, now),
        )
        row = conn.execute(
            "SELECT status FROM outreach_project WHERE id = ?", (project_id,)
        ).fetchone()
        if row is None:
            raise LookupError(f"no project {project_id}")
        conn.execute(
            "UPDATE outreach_project SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, project_id),
        )
        conn.execute(
            "INSERT INTO status_log (project_id, changed_by, old_status, new_status, changed_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (project_id, changed_by, row["status"], status, now),
        )
    return _must_get(conn, project_id)


def status_history(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM status_log WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()


# --- Companies already shown in a project (FR-FIND-04) ---


def add_shown(conn: sqlite3.Connection, project_id: int, companies: Iterable[str]) -> None:
    with conn:
        conn.executemany(
            "INSERT INTO shown_company (project_id, company_key) VALUES (?, ?) "
            "ON CONFLICT DO NOTHING",
            [(project_id, k) for k in {company_key(c) for c in companies} if k],
        )


def shown_keys(conn: sqlite3.Connection, project_id: int) -> set[str]:
    rows = conn.execute(
        "SELECT company_key FROM shown_company WHERE project_id = ?", (project_id,)
    ).fetchall()
    return {r[0] for r in rows}


def set_draft_recipients(
    conn: sqlite3.Connection, email_id: int, to: list[str], cc: list[str]
) -> Email:
    """Record the To/CC a draft was last shown with, so Send can refuse if they changed
    since (FR-EML-03). Only unsent drafts change; sent emails are blocked in SQL."""
    with conn:
        conn.execute(
            "UPDATE email SET to_json = ?, cc_json = ? WHERE id = ? AND status = 'draft'",
            (json.dumps(to), json.dumps(cc), email_id),
        )
    return _must_get_email(conn, email_id)


# --- Documents view: everything saved for a project (FR-MENU-07) ---


def list_emails(conn: sqlite3.Connection, project_id: int, kind: str) -> list[Email]:
    """Every version of `kind` for the project, oldest first (drafts, sent, discarded)."""
    rows = conn.execute(
        "SELECT * FROM email WHERE project_id = ? AND kind = ? ORDER BY version",
        (project_id, kind),
    ).fetchall()
    return [Email.from_row(r) for r in rows]


def send_record(conn: sqlite3.Connection, email_id: int) -> SendRecord | None:
    """Who sent this email and when (FR-ACC-03)."""
    row = conn.execute(
        "SELECT s.*, u.name AS sent_by_name FROM send_log s JOIN user u "
        "ON u.telegram_id = s.sent_by WHERE s.email_id = ? ORDER BY s.id LIMIT 1",
        (email_id,),
    ).fetchone()
    if row is None:
        return None
    return SendRecord(
        row["email_id"],
        row["sent_by"],
        row["sent_by_name"],
        json.loads(row["to_json"]),
        json.loads(row["cc_json"]),
        row["subject"],
        row["sent_at"],
    )


def document_counts(conn: sqlite3.Connection, project_id: int) -> dict[str, int]:
    """How many versions of each saved output and email kind the project has (0 left out)."""
    counts: dict[str, int] = {}
    for kind, n in conn.execute(
        "SELECT kind, COUNT(*) FROM stage_output WHERE project_id = ? GROUP BY kind",
        (project_id,),
    ):
        counts[kind] = n
    for kind, n in conn.execute(
        "SELECT kind, COUNT(*) FROM email WHERE project_id = ? GROUP BY kind", (project_id,)
    ):
        counts[kind] = n
    return counts
