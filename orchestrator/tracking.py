"""Reply tracking: find new replies, and the notice for each (FR-TRK-01 to 05).

The check reads Gmail only: no AI. Every project whose outreach email was sent is checked,
cancelled ones too (FR-TRK-04), with no end point (FR-TRK-05). A reply is saved first and
marked as notified only after Telegram took the notice, so none is lost or shown twice.
scheduler/reply_check.py runs this and sends the notices.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from auth import mailbox
from config import Config
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Btn, Screen, btn, screen
from orchestrator.stages import Stage
from storage.models import Project, Reply
from tools import data
from tools.mail import (
    FoundReply,
    MailBackend,
    MailError,
    MailMessage,
    MailUnavailable,
    ReplyWatch,
)
from tools.reply_text import new_text, summary

log = logging.getLogger(__name__)

MAX_BODY = 50_000
_BOUNCE_SENDERS = ("mailer-daemon@", "postmaster@")
NO_TEXT = "(no text, maybe only a picture or a file: open it in Gmail)"
NOT_RELATED_DONE = (
    "Marked as not related: this email thread is no longer tracked, and new messages in it "
    "are not reported."
)


@dataclass
class CheckResult:
    """How a check went. failed: projects that could not be checked this time."""

    complete: bool = True
    paused: bool = False  # the mailbox is not connected
    reconnect: bool = False  # send the Reconnect message now (FR-GML-04)
    failed: set[int] = field(default_factory=set)


def _watch(conn: sqlite3.Connection, project: Project, threads: list[str]) -> ReplyWatch:
    sent = data.sent_emails(conn, project.id)
    people = {a for e in sent for a in [*e.to, *e.cc]} | {*project.to, *project.cc}
    return ReplyWatch(
        threads=threads,
        addresses=sorted(people),
        since=datetime.fromisoformat(sent[0].sent_at),
        # Another project's thread is that project's reply, not a separate email of this one.
        ignore_threads=[
            *data.unlinked_threads(conn, project.id),
            *data.other_project_threads(conn, project.id),
        ],
        known_ids=frozenset(data.known_message_ids(conn, project.id)),
    )


def _made_id(m: MailMessage) -> str:
    """A few programs send no Message-ID. Made only from the message itself, never from the
    time of the check, so the same message is reported once."""
    parts = [m.thread_id, m.sender, m.subject, str(m.date), m.body]
    return f"<no-id.{hashlib.sha256(chr(0).join(parts).encode(errors='replace')).hexdigest()}>"


def _save(conn: sqlite3.Connection, project: Project, found: FoundReply) -> bool:
    m = found.message
    now = datetime.now(UTC)
    received = min(m.date.astimezone(UTC), now) if m.date else now
    when = received.isoformat(timespec="seconds")
    bounce = m.sender.startswith(_BOUNCE_SENDERS)
    return data.record_reply(
        conn,
        project.id,
        message_id=m.message_id or _made_id(m),
        thread_id=m.thread_id,
        kind="bounce" if bounce else "reply",
        same_thread=found.same_thread,
        sender=m.sender,
        subject=" ".join(m.subject.split()),
        body=m.body[:MAX_BODY],
        received_at=when,
    )


async def check_all(
    conn: sqlite3.Connection, cfg: Config, mail_factory: Callable[[Config], MailBackend]
) -> CheckResult:
    """One round over every tracked project (FR-TRK-01). Saves what is new."""
    result = CheckResult()
    projects = data.tracked_projects(conn)
    for i, project in enumerate(projects):
        try:
            threads = data.list_threads(conn, project.id)
            if not threads:  # Gmail had not filed the sent copy when it was sent
                first = data.sent_emails(conn, project.id)[0]
                thread = await mailbox.find_thread(
                    conn, cfg, first.mail_message_id or "", mail_factory
                )
                if thread:
                    data.add_thread(conn, project.id, thread, "sent")
                    threads = [thread]
            watch = _watch(conn, project, threads)
            found = await mailbox.check_replies(conn, cfg, watch, mail_factory)
            new = [_save(conn, project, f) for f in found]
            if any(new):
                log.info("project %s: %d new message(s)", project.id, sum(new))
        except mailbox.MailboxNotReady:
            return CheckResult(complete=False, paused=True)
        except mailbox.LoginRejected as err:  # FR-GML-04: pause until Reconnect
            return CheckResult(complete=False, paused=True, reconnect=err.notify_owner)
        except MailUnavailable as err:  # Gmail is down: the rest would fail too
            log.warning("reply check stopped, Gmail is not reachable: %s", err)
            result.complete = False
            result.failed |= {p.id for p in projects[i:]}
            return result
        except MailError as err:
            log.warning("reply check failed for project %s: %s", project.id, err)
            result.failed.add(project.id)
        except Exception:  # one odd email must not stop the other projects
            log.exception("reply check failed for project %s", project.id)
            result.failed.add(project.id)
    return result


# --- The notice and its buttons (FR-TRK-02) ---


def _rows(project: Project, reply: Reply) -> list[list[Btn]]:
    cancelled = project.stage == Stage.CANCELLED
    rows = [[btn(s.VIEW_REPLY, s.REPLY_VIEW, project.id, reply.id)]]
    if reply.kind == "reply" and not cancelled:
        rows.append([btn(s.ANSWER_REPLY, s.REPLY_ANSWER, project.id)])
    if cancelled:  # FR-TRK-04
        rows.append([btn(s.REOPEN_PROJECT, s.REOPEN_ACT, project.id)])
    if reply.kind == "reply" and not reply.same_thread:  # FR-GML-07
        rows.append([btn(s.NOT_RELATED, s.REPLY_UNLINK, project.id, reply.id)])
    rows.append([btn(s.OPEN_PROJECT, s.OPEN, project.id)])
    return rows


def _head(project: Project, reply: Reply) -> str:
    if reply.kind == "bounce":
        return (
            f'Delivery problem for "{project.name}" ({project.company}): Gmail reports that an '
            "email was delayed or not delivered. Check the address."
        )
    where = "In the same thread" if reply.same_thread else "Separate email (new thread)"
    return (
        f'Reply {reply.number} for "{project.name}" ({project.company})\n'
        f"{where}\nFrom: {reply.sender}\nReceived: {s.when(reply.received_at)}\n"
        f"Subject: {reply.subject or '(none)'}"
    )


def notice_screen(project: Project, reply: Reply) -> Screen:
    text = f"{_head(project, reply)}\n\n{summary(new_text(reply.body)) or NO_TEXT}"
    if project.stage == Stage.CANCELLED:
        text += "\n\nThis project is cancelled. To answer, press Reopen project first."
    return screen(text, *_rows(project, reply))


def _reply(ctx: Ctx, project: Project, args: list[str]) -> Reply | None:
    reply = data.get_reply(ctx.conn, int(args[0])) if args and args[0].isdigit() else None
    return reply if reply is not None and reply.project_id == project.id else None


async def on_view(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """View reply: all of the new text, with the same buttons again."""
    reply = _reply(ctx, project, args)
    if reply is None:
        return [screen(s.STALE)]
    text = f"{_head(project, reply)}\n\n{new_text(reply.body) or NO_TEXT}"
    return [screen(text, *_rows(project, reply))]


async def on_not_related(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """FR-GML-07: stop tracking a separate email's thread."""
    reply = _reply(ctx, project, args)
    if reply is None or reply.same_thread or reply.kind != "reply":
        return [screen(s.STALE)]
    data.unlink_thread(ctx.conn, project.id, reply.thread_id)
    data.refresh_thread_state(ctx.conn, project.id)
    return [screen(NOT_RELATED_DONE, [btn(s.OPEN_PROJECT, s.OPEN, project.id)])]
