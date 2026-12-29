"""Approve & Send (outreach and follow-ups) and the Send follow-up menu.

An email goes out only when Approve & Send is pressed (FR-EML-06). Every problem
keeps the draft unsent and says what to do next (NFR-INT-01, NFR-INT-03, FR-GML-04,
FR-GML-05). Follow-ups go into one thread only (FR-GML-08).
"""

from __future__ import annotations

import logging

from auth import mailbox
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.outreach import draft_or_stale, show_draft, with_sources
from orchestrator.screens import Screen, btn, screen
from orchestrator.stages import Stage
from storage.models import Email, Project
from tools import data
from tools import signoff as signoff_tool
from tools.mail import (
    MailError,
    MailMaybeSent,
    MailUnavailable,
    OutgoingEmail,
    RecipientNotAllowed,
    reply_subject,
)
from tools.reply_text import new_text

log = logging.getLogger(__name__)

KIND_LABELS = {"reminder": s.REMINDER, "thank_you": s.THANK_YOU, "answer": s.ANSWER_QUERY}
SENDING = "Sending…"
NOT_CONNECTED = (
    "Gmail is not connected, so nothing was sent. Your draft is kept. "
    "Send /setup, then press Approve & Send again."
)
LOGIN_REJECTED = "Not sent: Gmail rejected the login. Your draft is kept."
MAYBE_SENT = (
    "The connection broke while sending, so the email may or may not have gone out. "
    "Check Sent Mail in Gmail before pressing Approve & Send again. The draft is kept as unsent."
)
UNAVAILABLE = (
    "Not sent: Gmail could not be reached or is limiting sending right now. "
    "Your draft is kept. Try Approve & Send again later."
)  # NFR-INT-03
RECIPIENTS_CHANGED = (
    "Not sent: To or CC changed since this draft was shown. Check the draft below, "
    "then press Approve & Send again."
)
SENT_NOT_SAVED = (
    "The email was sent, but the bot could not save that it was sent. "
    "Do not press Approve & Send again. Check Sent Mail in Gmail and the bot log."
)
NO_SIGNOFF = (
    "Your sign-off file was not found, so the email went as plain text without it. "
    "Put email_signoff.html and its images in templates/email signoffs/ for the next email."
)
FAILED = "Not sent: something went wrong with Gmail. Your draft is kept. Try again later."
NO_RECIPIENTS = "Add a To address first: press Edit To / CC."
MAX_REMINDERS_TEXT = (
    f"You have sent {data.MAX_REMINDERS} reminders, the most allowed. "
    "Record how it went with /update_status."
)  # FR-FUP-02
NOT_SENT_YET = "Follow-ups come after the outreach email is sent."
ASK_REASON = "Type what you are thanking them for, e.g. for the meeting on Tuesday."
ASK_QUESTION = "Paste their question (or the part of their reply to answer)."
DISCARDED = "Draft discarded. Re-draft or back to menu?"
MAX_INPUT = 2000
MAX_REPLY = 8000  # characters of one reply given to the Writer
REPLIED_SINCE = (
    "Not sent: they replied after this reminder was written. Answer their reply instead, or use "
    "Send follow-up on the project to write a new reminder."
)
NO_REPLY = "There is no reply to answer yet."
REPLY_WITHOUT_TEXT = (
    "Their latest reply has no text I can read. Open it in Gmail, then paste their question here."
)


def tracking_note(seconds: int) -> str:
    """FR-EML-07: reply tracking starts when the email is sent."""
    every = f"{seconds // 60} minutes" if seconds >= 120 else f"{seconds} seconds"
    return f"Reply tracking is on: I check every {every} and message you when they reply."


def _recipients_line(to: list[str], cc: list[str]) -> str:
    return f"To: {', '.join(to)}\nCC: {', '.join(cc) or '(none)'}"


# --- Follow-up drafts (FR-FUP-03 to 06) ---


def followup_screen(project: Project, draft: Email, intro: str = "") -> Screen:
    """FR-EML-03: To and CC above the subject."""
    label = KIND_LABELS.get(draft.kind, draft.kind)
    text = (
        f"Follow-up draft: {label} (version {draft.version}). {project.company}\n"
        f"{_recipients_line(project.to, project.cc)}\n"
        f"Subject: {draft.subject}\n\n{draft.body}\n{s.SIGNOFF_NOTE}"
    ) + s.club_facts(draft.based_on.get("club_sources"), "email")  # FR-KB-02
    if intro:
        text = f"{intro}\n\n{text}"
    return screen(
        text,
        [btn(s.APPROVE_SEND, s.SEND, project.id, draft.id)],
        [
            btn(s.REFINE, s.REFINE_EMAIL, project.id, draft.id),
            btn(
                s.SKIP if draft.based_on.get("auto") else s.DISCARD,
                s.DISCARD_ACT,
                project.id,
                draft.id,
            ),
        ],
    )


def follow_up_menu(project: Project) -> Screen:
    return screen(
        f'Send follow-up for "{project.name}" ({project.company}): which type?',
        [btn(s.REMINDER, s.FOLLOW_UP_KIND, project.id, "reminder")],
        [btn(s.THANK_YOU, s.FOLLOW_UP_KIND, project.id, "thank_you")],
        [btn(s.ANSWER_QUERY, s.FOLLOW_UP_KIND, project.id, "answer")],
    )


async def on_follow_up(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    if not data.outreach_sent(ctx.conn, project.id):
        return [screen(NOT_SENT_YET)]
    return [follow_up_menu(project)]


async def on_follow_up_kind(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    kind = args[0] if args else ""
    if not data.outreach_sent(ctx.conn, project.id):
        return [screen(NOT_SENT_YET)]
    if kind == "reminder":
        if project.reminder_count >= data.MAX_REMINDERS:
            return [screen(MAX_REMINDERS_TEXT)]
        return await make_followup(ctx, project, "reminder", "")
    if kind == "thank_you":
        ctx.await_text(project.id, "thanks_reason")
        return [screen(ASK_REASON)]
    if kind == "answer":
        ctx.await_text(project.id, "question")
        rows = []
        if data.list_replies(ctx.conn, project.id):  # FR-FUP-05: their reply, or pasted
            rows.append([btn(s.ANSWER_LATEST, s.REPLY_ANSWER, project.id)])
        return [screen(ASK_QUESTION, *rows)]
    return [screen(s.STALE)]


def _thread_subject(ctx: Ctx, project: Project, kind: str) -> str:
    """The subject of the thread the follow-up goes into, as a reply ("Re: ...")."""
    thread = data.followup_thread(ctx.conn, project.id, kind)
    theirs = [r for r in data.list_replies(ctx.conn, project.id) if r.thread_id == thread]
    if kind != "reminder" and theirs and theirs[-1].subject:
        return reply_subject(theirs[-1].subject)
    sent = data.sent_emails(ctx.conn, project.id)
    in_thread = [e for e in sent if e.conversation_id == thread] if thread else []
    first = (in_thread or sent or [None])[0]
    return reply_subject(first.subject) if first else "Re: MLDA @ NTU"


def conversation(ctx: Ctx, project: Project) -> list[dict]:
    """The whole conversation for the Writer, oldest first (FR-FUP-05): the club's emails
    and the company's replies, without quoted copies of earlier emails."""
    ours = [
        {"kind": e.kind, "from": "club", "subject": e.subject, "body": e.body,
         "sent_at": e.sent_at}
        for e in data.sent_emails(ctx.conn, project.id)
    ]
    theirs = [
        {"kind": "reply", "from": "company", "subject": r.subject,
         "body": new_text(r.body)[:MAX_REPLY], "sent_at": r.received_at}
        for r in data.list_replies(ctx.conn, project.id)
    ]
    return sorted([*ours, *theirs], key=lambda m: m["sent_at"])


async def make_followup(ctx: Ctx, project: Project, kind: str, given: str) -> list[Screen]:
    """A new follow-up draft from the same input each time (FR-FUP-06 Re-draft)."""
    draft = await draft_followup(ctx, project, kind, given)
    ctx.open(project.id)
    return [show_draft(ctx, project, draft)]


async def draft_followup(
    ctx: Ctx, project: Project, kind: str, given: str, auto: bool = False
) -> Email:
    """Write and save a follow-up draft. auto: made by the daily reminder job, which must
    not change the project the user has open."""
    company = project.company or ""
    thread = conversation(ctx, project)
    if kind == "reminder":
        outreach = next(
            (e for e in data.sent_emails(ctx.conn, project.id) if e.kind == "outreach"), None
        )
        original = {"subject": outreach.subject, "body": outreach.body} if outreach else {}
        made = await ctx.agents.write_reminder(
            project.id,
            company,
            original or {"subject": "", "body": ""},
            project.reminder_count + 1,
            thread,
        )
    elif kind == "thank_you":
        made = await ctx.agents.write_thank_you(project.id, company, given, thread)
    else:
        made = await ctx.agents.write_answer(project.id, company, given, thread)
    return data.create_email(
        ctx.conn,
        project.id,
        kind,
        _thread_subject(ctx, project, kind),
        made["body"],
        with_sources({"input": given, "auto": True} if auto else {"input": given}, made),
    )


async def on_answer_reply(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Answer their query: a draft from the company's latest reply (FR-FUP-05), which goes
    into that reply's thread (FR-GML-08)."""
    replies = data.list_replies(ctx.conn, project.id)
    if not replies:
        return [screen(NO_REPLY)]
    question = new_text(replies[-1].body)[:MAX_REPLY]
    if not question:
        ctx.await_text(project.id, "question")
        return [screen(REPLY_WITHOUT_TEXT)]
    return await make_followup(ctx, project, "answer", question)


async def on_followup_text(ctx: Ctx, project: Project, text: str, kind: str) -> list[Screen]:
    if len(text) > MAX_INPUT:
        return [screen(f"That is too long ({MAX_INPUT} characters at most). Type it shorter.")]
    return await make_followup(ctx, project, kind, text)


async def on_discard(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    email = draft_or_stale(ctx, project, args[0]) if args else None
    if email is None or email.kind == "outreach":
        return [screen(s.CLOSED)]
    data.discard_email(ctx.conn, email.id)
    return [
        screen(
            DISCARDED,  # FR-FUP-06
            [btn(s.REDRAFT, s.REDRAFT_ACT, project.id, email.id)],
            [btn(s.BACK_TO_MENU, s.MENU, "start")],
        )
    ]


async def on_redraft(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    try:
        email = data.get_email(ctx.conn, int(args[0]))
    except (IndexError, ValueError):
        return [screen(s.STALE)]
    if email is None or email.project_id != project.id or email.kind == "outreach":
        return [screen(s.STALE)]
    latest = data.latest_email(ctx.conn, project.id, email.kind)
    if email.status != "discarded" or latest is None or latest.id != email.id:
        return [screen(s.CLOSED)]  # Re-draft works once, on the latest discarded draft
    if email.kind == "reminder" and project.reminder_count >= data.MAX_REMINDERS:
        return [screen(MAX_REMINDERS_TEXT)]
    return await make_followup(ctx, project, email.kind, email.based_on.get("input", ""))


# --- Approve & Send ---


def _record(
    ctx: Ctx, project: Project, email: Email, message_id: str, thread_id: str | None, outreach: bool
) -> bool:
    """Save the send (tried twice). False if it could not be saved: the email went out,
    so the caller must say so and not offer Send again."""
    for attempt in (1, 2):
        try:
            data.record_sent(
                ctx.conn,
                email.id,
                ctx.user_id,
                ctx.user_name,
                project.to,
                project.cc,
                message_id,
                thread_id,
                Stage.PITCH if outreach else None,
            )
            return True
        except Exception:
            log.exception(
                "email %s sent (message %s) but saving it failed, attempt %d",
                email.id,
                message_id,
                attempt,
            )
    return False


def _headers(ctx: Ctx, project: Project, kind: str) -> tuple[str | None, list[str], str | None]:
    """(In-Reply-To, References, thread) that keep a follow-up in its one thread (FR-GML-08).

    answer, thank_you: reply to the company's latest message in the thread of their
    latest reply; reminder: reply to the club's last email in its thread.
    """
    thread = data.followup_thread(ctx.conn, project.id, kind)
    messages = data.thread_message_ids(ctx.conn, project.id, thread)
    if not messages and thread is not None:
        messages = data.thread_message_ids(ctx.conn, project.id, None)
    refs = [m for m, _, _ in messages]
    theirs = [m for m, _, company in messages if company]
    ours = [m for m, _, company in messages if not company]
    if kind == "reminder":
        reply_to = (ours or refs or [None])[-1]
    else:
        reply_to = (theirs or refs or [None])[-1]
    return reply_to, refs, thread


async def on_send(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """FR-EML-06: sent at once, only on this button."""
    email = draft_or_stale(ctx, project, args[0]) if args else None
    if email is None:
        return [screen(s.CLOSED)]
    outreach = email.kind == "outreach"

    def again(intro: str) -> list[Screen]:
        return [show_draft(ctx, project, email, intro)]

    if outreach and project.stage != Stage.EMAIL:
        return [screen(s.CLOSED)]
    if not outreach and not data.outreach_sent(ctx.conn, project.id):
        return [screen(NOT_SENT_YET)]
    if email.kind == "reminder" and project.reminder_count >= data.MAX_REMINDERS:
        return [screen(MAX_REMINDERS_TEXT)]
    if email.kind == "reminder" and data.replied_since(ctx.conn, project.id, email.created_at):
        # FR-FUP-01: a reminder is for "no reply"; this draft is out of date.
        return [
            screen(
                REPLIED_SINCE,
                [btn(s.ANSWER_REPLY, s.REPLY_ANSWER, project.id)],
                [btn(s.OPEN_PROJECT, s.OPEN, project.id)],
            )
        ]
    if not project.to:
        return again(NO_RECIPIENTS)
    if (email.to, email.cc) != (project.to, project.cc):  # FR-EML-03: send what was shown
        return again(RECIPIENTS_CHANGED)
    if not mailbox.mailbox_ready(ctx.conn, ctx.cfg):
        return again(NOT_CONNECTED)  # FR-ACC-04 / FR-GML-01: blocked until /setup works

    in_reply_to, references = None, []
    if not outreach:
        in_reply_to, references, _ = _headers(ctx, project, email.kind)
    message = OutgoingEmail(
        to=project.to,
        cc=project.cc,
        subject=email.subject,
        body=email.body,
        in_reply_to=in_reply_to,
        references=references,
        signoff=signoff_tool.load_signoff(),  # FR-GML-09: added by code, never by the AI
    )
    try:
        await ctx.say(SENDING)
    except Exception:  # a failed notice must not stop or confuse the send
        log.warning("could not show the sending notice", exc_info=True)
    try:
        sent = await mailbox.send(ctx.conn, ctx.cfg, message, backend_factory=ctx.mail_factory)
    except RecipientNotAllowed as err:  # FR-GML-05: name the address
        return again(
            "Not sent: test mode is on and these addresses are not in GMAIL_TEST_RECIPIENTS: "
            f"{', '.join(err.addresses)}. Change To / CC, or edit the setting in .env."
        )
    except mailbox.MailboxNotReady:
        return again(NOT_CONNECTED)
    except mailbox.LoginRejected as err:  # FR-GML-04
        extra = [s.reconnect_screen()] if err.notify_owner else []
        return [*again(LOGIN_REJECTED), *extra]
    except MailMaybeSent:
        return again(MAYBE_SENT)
    except MailUnavailable:
        return again(UNAVAILABLE)
    except MailError:
        log.exception("send failed")
        return again(FAILED)

    if not _record(ctx, project, email, sent.message_id, sent.thread_id, outreach):
        return [screen(SENT_NOT_SAVED)]
    record = data.last_send(ctx.conn, project.id)
    lines = [
        f'Sent: "{email.subject}"',
        _recipients_line(project.to, project.cc),  # FR-EML-07: confirm To/CC
        f"Sent by {record.sent_by_name} on {s.when(record.sent_at)}." if record else "",
    ]
    if sent.refused:
        lines.append(f"Gmail would not deliver to: {', '.join(sent.refused)}.")
    if message.signoff is None:
        lines.append(NO_SIGNOFF)
    lines.append(tracking_note(ctx.cfg.reply_check_seconds))
    if outreach:
        lines.append("\nDraft slides now?")
        return [
            screen(
                "\n".join(x for x in lines if x),
                [
                    btn(s.NOW, s.SLIDES, project.id, "now"),
                    btn(s.LATER, s.SLIDES, project.id, "later"),
                ],
            )
        ]
    ctx.open(project.id)
    return [screen("\n".join(x for x in lines if x), [btn(s.MENU_LABEL, s.MENU, "start")])]
