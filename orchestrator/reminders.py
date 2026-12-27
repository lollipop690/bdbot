"""The daily 7-day reminder draft (FR-FUP-01, FR-FUP-02).

A project is due when the club's last email is 7 or more days old with no reply, it is not
cancelled, and fewer than 2 reminders were sent. One draft per wait: after Skip the bot
does not draft again by itself. Nothing is sent without Approve & Send (FR-EML-06).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime, timedelta

from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.outreach import show_draft
from orchestrator.screens import Screen, btn, screen
from orchestrator.sending import draft_followup
from storage.models import Email, Project
from tools import data

log = logging.getLogger(__name__)

REMIND_AFTER = timedelta(days=7)
RETRY_AFTER = timedelta(hours=12)  # after an AI error: the next daily check, not a restart


def _waiting_draft(conn: sqlite3.Connection, project: Project) -> tuple[Email | None, bool]:
    """(a draft the owner has not seen yet, whether this wait already had a draft)."""
    made = [
        e
        for e in data.list_emails(conn, project.id, "reminder")
        if e.status != "sent" and e.created_at >= (project.last_email_at or "")
    ]
    if not made:
        return None, False
    seen = any(data.reminder_shown(conn, e.id) for e in made)
    last = made[-1]
    unseen = not seen and last.status == "draft" and bool(last.based_on.get("auto"))
    return (last if unseen else None), True


def due_projects(conn: sqlite3.Connection) -> list[Project]:
    before = (datetime.now(UTC) - REMIND_AFTER).isoformat(timespec="seconds")
    retry = (datetime.now(UTC) - RETRY_AFTER).isoformat(timespec="seconds")
    due = []
    for project in data.silent_projects(conn, before):
        unseen, had_draft = _waiting_draft(conn, project)
        may_write = not had_draft and not data.reminder_failed_since(conn, project.id, retry)
        if unseen is not None or may_write:
            due.append(project)
    return due


async def reminder_screen(ctx: Ctx, project: Project) -> tuple[Screen, int]:
    """(the reminder draft to show the owner, its email ID). Raises AgentError.

    Does not open the project: the owner may be in the middle of something else.
    """
    draft, _ = _waiting_draft(ctx.conn, project)
    if draft is None:
        draft = await draft_followup(ctx, project, "reminder", "", auto=True)
    intro = (
        f'No reply for "{project.name}" ({project.company}) since your last email on '
        f"{s.day(project.last_email_at)}. Here is reminder {project.reminder_count + 1} of "
        f"{data.MAX_REMINDERS}. Nothing is sent until you press Approve & Send."
    )
    return show_draft(ctx, project, draft, intro), draft.id


def failed_screen(project: Project, message: str) -> Screen:
    """NFR-INT-02: the AI step failed; the next daily check tries again."""
    return screen(
        f'A reminder is due for "{project.name}" ({project.company}), but the AI step did not '
        f"work ({message}). I will try again at the next daily check, or press Send follow-up "
        "to do it now.",
        [btn(s.SEND_FOLLOW_UP, s.FOLLOW_UP, project.id)],
    )
