"""/status: list the user's projects with stage and status (FR-MENU-06)."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from orchestrator import flow
from orchestrator.stages import STAGE_LABELS, STATUS_LABELS
from storage.models import Project

NO_PROJECTS = "You have no projects yet. Send /start and pick New outreach project."
HEADER = "Your projects (newest first):"
MAX_MESSAGE = 4000  # Telegram allows 4096 characters per message


def project_line(number: int, p: Project) -> str:
    company = p.company or "not chosen"
    # StrEnum keys match plain strings; unknown values are shown as stored.
    stage = STAGE_LABELS.get(p.stage, p.stage)
    status = STATUS_LABELS.get(p.status, p.status)
    return f"{number}. {p.name}\n   Company: {company} · Stage: {stage} · Status: {status}"


def split_messages(lines: list[str], limit: int = MAX_MESSAGE) -> list[str]:
    """Join lines into as few messages as fit under `limit` characters each."""
    messages: list[str] = []
    current = ""
    for line in lines:
        line = line[:limit]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            if current:
                messages.append(current)
            current = line
        else:
            current = candidate
    if current:
        messages.append(current)
    return messages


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
