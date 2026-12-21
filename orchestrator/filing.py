"""Project files: made from saved outputs, kept under data/, sent in Telegram (TR-15).

A file is built from one saved version (brief or deck) the first time it is needed, so
projects from before Stage 7 get theirs too. Later requests send the same file. Building
never calls an agent and never moves the project.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Btn, Screen, screen
from storage.models import Project, StageOutput
from tools import data, deck, files

log = logging.getLogger(__name__)

BRIEF_PDF = "brief_pdf"
DECK_PPTX = "deck_pptx"
NOTES_PDF = "notes_pdf"
# file -> the saved output it is made from
SOURCE = {BRIEF_PDF: "brief", DECK_PPTX: "deck", NOTES_PDF: "deck"}
NAMES = {
    BRIEF_PDF: "Brief PDF",
    DECK_PPTX: "Pitch deck (.pptx)",
    NOTES_PDF: "Meeting notes PDF",
}
FILL_IN = "Replace the [placeholder] text before you use it."


async def make_file(ctx: Ctx, project: Project, out: StageOutput, kind: str) -> Path:
    """The saved file for this version of the brief or deck; built if it is not there."""
    where = (ctx.data_dir, project.id, project.company, out.version)
    about = {
        "company": project.company or "",
        "project_id": project.id,
        "version": out.version,
        "date": s.day(out.created_at),
    }
    if kind == BRIEF_PDF:
        path = files.brief_path(*where)
        # The ranking this brief was written from, not a later one.
        rankings = data.output_versions(ctx.conn, project.id, "ranking")
        used = [r for r in rankings if r.created_at <= out.created_at]
        fit = {x["portfolio"]: x["score"] for x in used[-1].content["scores"]} if used else {}

        def build() -> bytes:
            return files.brief_pdf(out.content, fit=fit, **about)

    elif kind == NOTES_PDF:
        from orchestrator.outreach import slide_lines  # outreach imports this module

        path = files.notes_path(*where)
        headings = [slide_lines(sl)[0] for sl in out.content.get("slides", [])]

        def build() -> bytes:
            return files.meeting_notes_pdf(out.content, headings, **about)

    else:
        path = files.deck_path(*where)

        def build() -> bytes:
            return deck.build_deck(out.content, company=project.company or "")

    return await asyncio.to_thread(files.save_once, path, build, out.created_at)


def _reason(err: Exception) -> str:
    """Why it failed, in words that are safe and useful in Telegram."""
    if isinstance(err, deck.DeckError):
        return str(err)
    if isinstance(err, OSError):
        return f"saving on this computer failed: {err.strerror or 'disk error'}"
    return "building the file failed; details are in the log"


async def file_screen(
    ctx: Ctx, project: Project, out: StageOutput, kind: str, *rows: list[Btn], intro: str = ""
) -> Screen:
    """The file as a Telegram document, or a message saying what went wrong."""
    name = NAMES[kind]
    try:
        path = await make_file(ctx, project, out, kind)
    except Exception as err:  # FR-BRF-02, FR-PIT-06: a file problem never stops the project
        log.exception("could not make %s for project %s", kind, project.id)
        text = f"The {name} (version {out.version}) could not be made: {_reason(err)}."
        if kind == DECK_PPTX:
            return await _outline_screen(ctx, project, out, text, rows)
        return screen(f"{intro}{text} The text in this chat is saved. Try again later.", *rows)
    text = f"{intro}{name}, version {out.version}, for {project.company}."
    if kind == DECK_PPTX and "[placeholder" in str(out.content.get("slides")):
        text += f" {FILL_IN}"
    return screen(text, *rows, document=path)


async def _outline_screen(ctx: Ctx, project: Project, out: StageOutput, why: str, rows) -> Screen:
    """FR-PIT-03: no .pptx, so offer the deck as a text outline file."""
    from orchestrator.outreach import deck_text

    path = files.outline_path(ctx.data_dir, project.id, project.company, out.version)
    text = deck_text(project, out)
    try:
        await asyncio.to_thread(files.save_once, path, text.encode, out.created_at)
    except OSError:
        log.exception("could not save the deck outline for project %s", project.id)
        return screen(f"{why} The slide text is saved in BDBot. Try again later.", *rows)
    return screen(f"{why} Here is a text outline instead.", *rows, document=path)


async def delete_files(ctx: Ctx, project_id: int) -> str:
    """FR-NAV-03: delete the old company's files. Returns a warning, or "" when done."""
    try:
        await asyncio.to_thread(files.delete_project_files, ctx.data_dir, project_id)
    except OSError:
        log.exception("could not delete the old files of project %s", project_id)
        return (
            "Its files could not be deleted. Delete them by hand in "
            f"data/briefs/{project_id}/ and data/decks/{project_id}/."
        )
    return ""
