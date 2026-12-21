"""Project flow: the business rules behind each button and text reply.

press() handles a button, handle_text() a text message, and the *_command functions
/back, /cancel and /update_status. Each returns Screens for the bot to show. A button
works only while its project is at a stage where it makes sense; otherwise the user is
told the step is closed (old buttons can never move a project).
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Awaitable, Callable
from pathlib import Path

from agents.base import AgentError
from orchestrator import company, documents, outreach, projects, sending, tracking
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Screen, btn, screen
from orchestrator.stages import STAGE_LABELS, Stage
from storage.db import connect
from storage.models import Project
from tools import data

log = logging.getLogger(__name__)

AWAIT_PROJECT_NAME = "project_name"
MAX_NAME = data.MAX_PROJECT_NAME
NAME_TOO_LONG = f"That name is too long ({MAX_NAME} characters at most). Type a shorter name."

S = Stage
ALL = frozenset(Stage)
NOT_CANCELLED = ALL - {S.CANCELLED}
CHOOSING = frozenset({S.DRAFT, S.FIND})
BACK_FROM = frozenset({S.RESEARCH, S.MATCH, S.BRIEF, S.EMAIL})

Step = Callable[[Ctx, Project, list[str]], Awaitable[list[Screen]]]
TextStep = Callable[[Ctx, Project, str], Awaitable[list[Screen]]]

# action -> (step, stages where the button works). Cancelled projects send nothing:
# Reopen first.
BUTTONS: dict[str, tuple[Step, frozenset[str]]] = {
    s.HOW: (company.on_how, CHOOSING),
    s.PICK: (company.on_pick, CHOOSING),
    s.AGAIN: (company.on_again, CHOOSING),
    s.DUP: (company.on_dup, CHOOSING),
    s.NEXT: (outreach.on_next, frozenset({S.RESEARCH, S.BRIEF})),
    s.APPROVE_PF: (outreach.on_approve, frozenset({S.MATCH})),
    s.EDIT_PF: (outreach.on_edit_portfolios, frozenset({S.MATCH})),
    s.TOGGLE_PF: (outreach.on_toggle, frozenset({S.MATCH})),
    s.DONE_PF: (outreach.on_done_portfolios, frozenset({S.MATCH})),
    s.RECIPIENTS: (outreach.on_recipients, frozenset({S.EMAIL})),
    s.CONTACT: (outreach.on_contact, frozenset({S.EMAIL})),
    s.REFINE_EMAIL: (outreach.on_refine, NOT_CANCELLED),  # outreach (stage 5) or a follow-up
    s.SEND: (sending.on_send, NOT_CANCELLED),  # checked by kind inside
    s.SLIDES: (outreach.on_slides, frozenset({S.PITCH})),
    s.DECK: (outreach.on_deck, frozenset({S.PITCH, S.DECK_READY})),
    s.BACK_ACT: (projects.on_back, BACK_FROM),
    s.BACK_TO: (projects.on_back_to, BACK_FROM),
    s.CANCEL_ACT: (projects.on_cancel, ALL),
    s.REOPEN_ACT: (projects.on_reopen, frozenset({S.CANCELLED})),
    s.RESUME_ACT: (projects.on_resume, NOT_CANCELLED),
    s.OPEN: (projects.on_open, ALL),
    s.FOLLOW_UP: (sending.on_follow_up, NOT_CANCELLED),
    s.FOLLOW_UP_KIND: (sending.on_follow_up_kind, NOT_CANCELLED),
    s.REPLY_VIEW: (tracking.on_view, ALL),  # FR-TRK-02, FR-TRK-04
    s.REPLY_ANSWER: (sending.on_answer_reply, NOT_CANCELLED),
    s.REPLY_UNLINK: (tracking.on_not_related, ALL),  # FR-GML-07
    s.DISCARD_ACT: (sending.on_discard, NOT_CANCELLED),
    s.REDRAFT_ACT: (sending.on_redraft, NOT_CANCELLED),
    s.STATUS_PICK: (projects.on_status_pick, ALL),
    s.STATUS_SET: (projects.on_status_set, ALL),
    s.DOCS: (documents.on_documents, ALL),  # FR-MENU-07: read-only
    s.DOC: (documents.on_document, ALL),
    s.DOC_VERSIONS: (documents.on_versions, ALL),
}


def _address_step(field: str) -> TextStep:
    async def step(ctx: Ctx, project: Project, text: str) -> list[Screen]:
        return await outreach.on_address_text(ctx, project, text, field)

    return step


def _followup_step(kind: str) -> TextStep:
    async def step(ctx: Ctx, project: Project, text: str) -> list[Screen]:
        return await sending.on_followup_text(ctx, project, text, kind)

    return step


# awaited text -> (step, stages where it is still wanted)
TEXTS: dict[str, tuple[TextStep, frozenset[str]]] = {
    "criteria": (company.on_criteria_text, CHOOSING),
    "company": (company.on_company_text, CHOOSING),
    "to_address": (_address_step("to_address"), frozenset({S.EMAIL})),
    "cc_address": (_address_step("cc_address"), frozenset({S.EMAIL})),
    "contact_focus": (outreach.on_focus_text, frozenset({S.EMAIL})),
    "add_contact": (outreach.on_add_contact_text, frozenset({S.EMAIL})),  # FR-CON-05
    "refine": (outreach.on_refine_text, NOT_CANCELLED),
    "deck_edit": (outreach.on_deck_edit_text, frozenset({S.PITCH, S.DECK_READY})),
    "thanks_reason": (_followup_step("thank_you"), NOT_CANCELLED),
    "question": (_followup_step("answer"), NOT_CANCELLED),
}


def open_database(path: Path) -> sqlite3.Connection:
    """Open the project database and apply new migrations (called once at start-up)."""
    return connect(path)


def reset_chat(conn: sqlite3.Connection, chat_id: int) -> None:
    """/start: forget any awaited text or pending choice; keep the open project."""
    state = data.get_chat_state(conn, chat_id)
    if state is not None and (state.awaiting is not None or state.pending):
        data.set_chat_state(conn, chat_id, state.project_id, None)


def begin_new_project(conn: sqlite3.Connection, chat_id: int) -> None:
    """New outreach project pressed: wait for the project name (FR-MENU-02)."""
    data.set_chat_state(conn, chat_id, None, AWAIT_PROJECT_NAME)


def projects_for_status(conn: sqlite3.Connection, owner_id: int) -> list[Project]:
    """The user's projects, newest first, for /status (FR-MENU-06)."""
    return data.list_projects(conn, owner_id=owner_id)


async def press(ctx: Ctx, action: str, args: list[str]) -> list[Screen]:
    """A button press. Unknown, old or closed buttons do nothing but say so."""
    ctx.load_state()
    if action == s.MENU:
        choice = args[0] if args else ""
        if choice == "new":
            begin_new_project(ctx.conn, ctx.chat_id)
            return [screen(s.ASK_PROJECT_NAME)]
        if choice == "existing":
            return await projects.show_existing(ctx)
        if choice == "start":
            reset_chat(ctx.conn, ctx.chat_id)
            return [s.start_screen()]
        return [screen(s.STALE)]
    if action == s.STATUS_LIST:
        return await projects.status_list(ctx)

    route = BUTTONS.get(action)
    if route is None or not args or not args[0].isdigit():
        return [screen(s.STALE)]
    project = data.get_project(ctx.conn, int(args[0]))
    if project is None:
        return [screen(s.STALE)]
    step, stages = route
    if project.stage not in stages:
        return [screen(s.CLOSED)]
    # Pressing a button ends any text wait; the step reads ctx.pending first if it needs it.
    pending = ctx.pending
    ctx.open(project.id)
    ctx.pending = pending
    try:
        return await step(ctx, project, args[1:])
    except outreach.MoveRefused:
        log.warning("stage move refused for project %s", project.id)
        return [screen(s.CLOSED)]
    except AgentError as err:  # NFR-INT-02: say what failed; the stage is unchanged
        log.warning("AI step failed for project %s: %s", project.id, err)
        return [ai_failed(ctx, project.id, err, btn(s.RETRY, action, *args))]


async def handle_text(ctx: Ctx, text: str) -> list[Screen]:
    """A text message: give it to the step that waits for it, if any."""
    ctx.load_state()
    text = text.strip()
    if not text:
        return [screen(s.TEXT_HINT)]
    if ctx.awaiting == AWAIT_PROJECT_NAME:
        if len(" ".join(text.split())) > MAX_NAME:
            return [screen(NAME_TOO_LONG)]  # still waiting for a name
        # FR-MENU-02: any name, no duplicate check on names.
        project = data.create_project(ctx.conn, text, ctx.user_id, ctx.user_name)
        ctx.open(project.id)
        return [company.how_screen(project, f'Project "{project.name}" saved.')]

    project = data.get_project(ctx.conn, ctx.open_project_id) if ctx.open_project_id else None
    if project is None:
        return [screen(s.TEXT_HINT)]
    route = TEXTS.get(ctx.awaiting or "")
    if route is None:
        if project.stage == Stage.MATCH:  # FR-MAT-06: a question about the ranking
            try:
                return await outreach.on_ranking_question(ctx, project, text)
            except AgentError as err:
                log.warning("AI step failed for project %s: %s", project.id, err)
                return [ai_failed(ctx, project.id, err)]
        return [screen(s.TEXT_HINT)]
    step, stages = route
    if project.stage not in stages:
        ctx.open(project.id)
        return [screen(s.CLOSED)]
    awaiting, pending = ctx.awaiting, dict(ctx.pending)
    try:
        return await step(ctx, project, text)
    except outreach.MoveRefused:
        log.warning("stage move refused for project %s", project.id)
        return [screen(s.CLOSED)]
    except AgentError as err:  # NFR-INT-02: keep waiting for the same text
        log.warning("AI step failed for project %s: %s", project.id, err)
        ctx.await_text(project.id, awaiting, pending)
        return [ai_failed(ctx, project.id, err)]


def ai_failed(ctx: Ctx, project_id: int, err: AgentError, retry=None) -> Screen:
    """NFR-INT-02, NFR-USE-02: what failed, that nothing changed, and what to do next."""
    project = data.get_project(ctx.conn, project_id)
    where = STAGE_LABELS.get(project.stage, project.stage) if project else "its stage"
    text = (
        f"The AI step did not work ({err.agent}: {err.message}). Nothing was changed: "
        f"the project is still at {where}. "
    )
    if retry is not None:
        return screen(text + "Press Retry, or try again later.", [retry])
    return screen(text + "Send the same text again to retry, or try again later.")


async def back_command(ctx: Ctx) -> list[Screen]:
    ctx.load_state()
    return await projects.back_command(ctx)


async def cancel_command(ctx: Ctx) -> list[Screen]:
    ctx.load_state()
    return await projects.cancel_command(ctx)


async def update_status_command(ctx: Ctx) -> list[Screen]:
    ctx.load_state()
    return await projects.update_status_command(ctx)
