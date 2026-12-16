"""A: Existing project (list, open, Resume, Reopen, Send follow-up), Cancel, Back and
/update_status.

FR-MENU-04, FR-MENU-05, FR-NAV-01, FR-NAV-02, FR-NAV-04, FR-NAV-05, FR-STS-01 to 03.
"""

from __future__ import annotations

from orchestrator import company, outreach
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Screen, btn, screen
from orchestrator.stages import (
    STAGE_LABELS,
    STAGE_NUMBER,
    STATUS_LABELS,
    THREAD_LABELS,
    Stage,
    back_targets,
)
from storage.models import Project
from tools import data

LIST_SIZE = 8  # FR-MENU-04: up to 8 latest projects
NO_PROJECTS = "No projects yet. Press New outreach project to start one."
LOCKED = "The outreach email is sent, so earlier stages are locked."  # FR-NAV-01
NO_BACK = "Back works on stages 2 to 5, until the outreach email is sent."
BACK_TO_FIND_NOTE = (
    "Back at stage 1. Pick the same company to keep your saved work; "
    "a new company deletes everything saved after stage 1."
)
STATUS_CHOICES = (
    ("meeting_set", "Meeting set"),
    ("meeting_done", "Meeting done"),
    ("partnered", "Partnered"),
    ("declined", "Declined"),
)


def project_card(ctx: Ctx, p: Project) -> str:
    """FR-MENU-04 fields, the duplicate flag and links (FR-DUP-03), and the sender (FR-ACC-03)."""
    stage = STAGE_LABELS.get(p.stage, p.stage)
    if p.stage == Stage.CANCELLED and p.cancelled_at_stage:
        stage += f" (at {STAGE_LABELS.get(p.cancelled_at_stage, p.cancelled_at_stage)})"
    lines = [
        f'"{p.name}"',
        f"Company: {p.company or 'not chosen'}",
        f"Stage: {stage}",
        f"Thread: {THREAD_LABELS.get(p.thread_state, p.thread_state)}",
        f"Status: {STATUS_LABELS.get(p.status, p.status)}",
        f"Owner: {p.owner_name}",
    ]
    if p.is_duplicate:
        linked = ", ".join(f'"{x.name}"' for x in data.linked_projects(ctx.conn, p.id))
        lines.append(f"Duplicate: yes, linked to {linked or 'earlier projects'}")
    record = data.last_send(ctx.conn, p.id)
    if record:
        lines.append(f"Last email sent by {record.sent_by_name} on {s.when(record.sent_at)}")
    return "\n".join(lines)


async def show_existing(ctx: Ctx) -> list[Screen]:
    """FR-MENU-04: up to 8 latest projects with their fields; open one with its button."""
    projects = data.list_projects(ctx.conn, limit=LIST_SIZE)
    if not projects:
        return [screen(NO_PROJECTS, [btn(s.NEW_PROJECT, s.MENU, "new")])]
    blocks = [f"{i}. {project_card(ctx, p)}" for i, p in enumerate(projects, start=1)]
    rows = [
        [btn(f"{i}. {s.short(p.name, 30)}", s.OPEN, p.id)] for i, p in enumerate(projects, start=1)
    ]
    return [screen("Your latest projects. Open one:\n\n" + "\n\n".join(blocks), *rows)]


async def on_open(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """FR-MENU-05: Resume, Reopen (cancelled), Send follow-up (after the email is sent);
    FR-MENU-07: Documents when anything is saved.
    No Update status button (FR-STS-01)."""
    ctx.open(project.id)
    rows = []
    if project.stage == Stage.CANCELLED:
        rows.append([btn(s.REOPEN, s.REOPEN_ACT, project.id)])
    else:
        rows.append([btn(s.RESUME, s.RESUME_ACT, project.id)])
    if data.outreach_sent(ctx.conn, project.id) and project.stage != Stage.CANCELLED:
        rows.append([btn(s.SEND_FOLLOW_UP, s.FOLLOW_UP, project.id)])
    if data.document_counts(ctx.conn, project.id):  # FR-MENU-07
        rows.append([btn(s.DOCUMENTS, s.DOCS, project.id)])
    return [screen(project_card(ctx, project), *rows)]


async def show_stage(ctx: Ctx, project: Project, intro: str = "") -> list[Screen]:
    """The project's current stage with its saved outputs (FR-NAV-02, FR-NAV-05)."""
    ctx.open(project.id)
    st = project.stage
    if st == Stage.DRAFT:
        return [company.how_screen(project, intro)]
    if st == Stage.FIND:
        return [company.stage1_screen(ctx, project, intro)]
    if st == Stage.RESEARCH:
        return await outreach.enter_research(ctx, project, intro)
    if st == Stage.MATCH:
        return await outreach.enter_match(ctx, project, intro)
    if st == Stage.BRIEF:
        screens = await outreach.enter_brief(ctx, project)
        return [screen(intro), *screens] if intro else screens
    if st == Stage.EMAIL:
        if not project.to:
            return [outreach.recipients_screen(project, intro)]
        return [await outreach.outreach_draft(ctx, project, intro)]
    if st in (Stage.PITCH, Stage.DECK_READY):
        return await outreach.enter_pitch(ctx, project, intro)  # FR-PIT-05
    return [screen(s.CLOSED)]


async def on_resume(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    return await show_stage(ctx, project)


async def on_reopen(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """FR-NAV-05: back to the saved stage with the saved outputs."""
    project = data.reopen_project(ctx.conn, project.id)
    label = STAGE_LABELS.get(project.stage, project.stage)
    return await show_stage(ctx, project, f'Reopened "{project.name}" at stage {label}.')


async def cancel(ctx: Ctx, project: Project) -> list[Screen]:
    """FR-NAV-04: cancelled and kept; counts in the duplicate check; can be reopened."""
    if project.stage == Stage.CANCELLED:
        return [
            screen(
                f'"{project.name}" is already cancelled.', [btn(s.REOPEN, s.REOPEN_ACT, project.id)]
            )
        ]
    project = data.cancel_project(ctx.conn, project.id)
    ctx.open(project.id)
    label = STAGE_LABELS.get(project.cancelled_at_stage, project.cancelled_at_stage)
    return [
        screen(
            f'"{project.name}" cancelled at stage {label}. It is kept, counts in the duplicate '
            "check. Reopen it here or later from "
            "/start > Existing outreach project.",
            [btn(s.REOPEN, s.REOPEN_ACT, project.id)],
            [btn(s.MENU_LABEL, s.MENU, "start")],
        )
    ]


async def on_cancel(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    return await cancel(ctx, project)


def _open_project(ctx: Ctx) -> Project | None:
    pid = ctx.open_project_id
    return data.get_project(ctx.conn, pid) if pid is not None else None


async def cancel_command(ctx: Ctx) -> list[Screen]:
    project = _open_project(ctx)
    if project is None:
        return [screen(s.NO_OPEN)]
    return await cancel(ctx, project)


def back_screen(ctx: Ctx, project: Project) -> Screen:
    """FR-NAV-01: Back on stages 2-5 until the email is sent; any earlier stage 1-4."""
    if data.outreach_sent(ctx.conn, project.id):
        return screen(LOCKED)
    targets = back_targets(project.stage)
    if not targets:
        return screen(NO_BACK)
    rows = [[btn(f"{STAGE_LABELS[t]}", s.BACK_TO, project.id, t)] for t in targets]
    return screen(f'"{project.name}": go back to which stage? Saved work is reused.', *rows)


async def on_back(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    ctx.open(project.id)
    return [back_screen(ctx, project)]


async def back_command(ctx: Ctx) -> list[Screen]:
    project = _open_project(ctx)
    if project is None:
        return [screen(s.NO_OPEN)]
    return [back_screen(ctx, project)]


async def on_back_to(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    if data.outreach_sent(ctx.conn, project.id):
        return [screen(LOCKED)]
    target = args[0] if args else ""
    if target not in [t.value for t in back_targets(project.stage)]:
        return [screen(s.CLOSED)]
    project = data.set_stage(ctx.conn, project.id, target)
    intro = (
        BACK_TO_FIND_NOTE
        if target == Stage.FIND
        else f"Back at stage {STAGE_NUMBER[Stage(target)]}."
    )
    return await show_stage(ctx, project, intro)


# --- /update_status (FR-STS-01 to 03, NFR-SEC-04) ---


def status_screen(project: Project) -> Screen:
    now = STATUS_LABELS.get(project.status, project.status)
    rows = [[btn(label, s.STATUS_SET, project.id, code)] for code, label in STATUS_CHOICES]
    rows.append([btn(s.OTHER_PROJECT, s.STATUS_LIST)])
    return screen(f'Set the status of "{project.name}" (now: {now}):', *rows)


async def status_list(ctx: Ctx) -> list[Screen]:
    """FR-STS-02: which project?"""
    projects = data.list_projects(ctx.conn, limit=LIST_SIZE)
    if not projects:
        return [screen(NO_PROJECTS, [btn(s.NEW_PROJECT, s.MENU, "new")])]
    rows = [
        [
            btn(
                f"{s.short(p.name, 28)} ({STATUS_LABELS.get(p.status, p.status)})",
                s.STATUS_PICK,
                p.id,
            )
        ]
        for p in projects
    ]
    return [screen("Which project's status do you want to set?", *rows)]


async def update_status_command(ctx: Ctx) -> list[Screen]:
    project = _open_project(ctx)
    if project is None:
        return await status_list(ctx)
    return [status_screen(project)]


async def on_status_pick(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    ctx.open(project.id)
    return [status_screen(project)]


async def on_status_set(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    code = args[0] if args else ""
    if code not in dict(STATUS_CHOICES):
        return [screen(s.STALE)]
    project = data.set_status(ctx.conn, project.id, code, ctx.user_id, ctx.user_name)
    text = f'Status of "{project.name}": {STATUS_LABELS[code]}. Logged.'
    rows = []
    if code == "meeting_done" and data.outreach_sent(ctx.conn, project.id):  # FR-FUP-04
        text += "\nDraft a thank-you email?"
        rows.append([btn(s.DRAFT_THANK_YOU, s.FOLLOW_UP_KIND, project.id, "thank_you")])
    rows.append([btn(s.MENU_LABEL, s.MENU, "start")])
    return [screen(text, *rows)]
