"""/status: list the user's projects with stage and status (FR-MENU-06)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.common import split_messages
from orchestrator import flow
from orchestrator.stages import STAGE_LABELS, STATUS_LABELS
from storage.models import Project

NO_PROJECTS = "You have no projects yet. Send /start and pick New outreach project."
HEADER = "Your projects (newest first):"


def project_line(number: int, p: Project) -> str:
    company = p.company or "not chosen"
    # StrEnum keys match plain strings; unknown values are shown as stored.
    stage = STAGE_LABELS.get(p.stage, p.stage)
    status = STATUS_LABELS.get(p.status, p.status)
    return f"{number}. {p.name}\n   Company: {company} · Stage: {stage} · Status: {status}"


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    conn = context.bot_data["db"]
    projects = flow.projects_for_status(conn, update.effective_user.id)
    if not projects:
        await update.effective_message.reply_text(NO_PROJECTS)
        return
    lines = [HEADER] + [project_line(i, p) for i, p in enumerate(projects, start=1)]
    lines.append("Send /start to open the menu.")
    for text in split_messages(lines):
        await update.effective_message.reply_text(text)
