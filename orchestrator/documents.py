"""Documents: view everything saved for a project, read-only (FR-MENU-07).

Opened from an existing project. Shows the latest version of each document; older
versions are listed on request. Viewing never changes the project or its stage.
The files (brief PDF, deck .pptx, meeting notes PDF) are made from the saved brief and
deck, one per version (orchestrator/filing.py).
"""

from __future__ import annotations

from orchestrator import filing
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.outreach import brief_text, deck_text, profile_text, ranking_lines
from orchestrator.screens import Screen, btn, screen
from storage.models import Email, Project, StageOutput
from tools import data

OUTPUT_KINDS = ("search_round", "profile", "ranking", "brief", "deck")
EMAIL_KINDS = ("outreach", "reminder", "thank_you", "answer")
# Shown in this order.
LABELS = {
    "search_round": "Search results",
    "profile": "Company profile",
    "ranking": "Portfolio ranking",
    "brief": "Brief",
    filing.BRIEF_PDF: filing.NAMES[filing.BRIEF_PDF],
    "outreach": "Outreach email",
    "reminder": "Reminders",
    "thank_you": "Thank-you emails",
    "answer": "Answers",
    "deck": "Pitch deck, agenda and talking points",
    filing.DECK_PPTX: filing.NAMES[filing.DECK_PPTX],
    filing.NOTES_PDF: filing.NAMES[filing.NOTES_PDF],
}
EMAIL_LABELS = {
    "outreach": "Outreach email",
    "reminder": "Reminder",
    "thank_you": "Thank-you email",
    "answer": "Answer",
}
NO_DOCUMENTS = "No documents are saved for this project yet."
STATUS_TEXT = {"draft": "draft, not sent", "discarded": "discarded, not sent"}


def has_documents(ctx: Ctx, project: Project) -> bool:
    return bool(data.document_counts(ctx.conn, project.id))


def _back_rows(project: Project) -> list[list]:
    return [[btn(s.BACK_TO_PROJECT, s.OPEN, project.id)]]


async def on_documents(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """The list of saved documents, one button each."""
    counts = data.document_counts(ctx.conn, project.id)
    if not counts:
        return [screen(NO_DOCUMENTS, *_back_rows(project))]
    rows = []
    for kind, label in LABELS.items():
        n = counts.get(filing.SOURCE.get(kind, kind), 0)
        if not n:
            continue
        if kind == "search_round":
            text = f"{label} ({n} round{'s' if n > 1 else ''})"
        elif n > 1:
            text = (
                f"{label} ({n} versions)"
                if kind in OUTPUT_KINDS or kind in filing.SOURCE or kind == "outreach"
                else (f"{label} ({n})")
            )
        else:
            text = label
        rows.append([btn(text, s.DOC, project.id, kind)])
    rows.extend(_back_rows(project))
    return [screen(f'Documents for "{project.name}" ({project.company or "no company"}):', *rows)]


def _output_text(project: Project, out: StageOutput) -> str:
    if out.kind == "profile":
        return profile_text(project, out)
    if out.kind == "ranking":
        return "\n".join(ranking_lines(project, out)) + (
            f"\n\nSelected now: {', '.join(project.portfolios) or 'none'}"
        )
    if out.kind == "brief":
        return brief_text(project, out)
    if out.kind == "deck":
        return deck_text(project, out)
    c = out.content  # search_round
    lines = [f"Search round {c.get('round', out.version)}: {c.get('criteria', '')}"]
    for i, comp in enumerate(c.get("companies", []), start=1):
        lines.append(f"\n{i}. {comp.get('name', '')}: {comp.get('description', '')}")
        lines.append(f"   Why: {comp.get('fit_reason', '')}")
        if comp.get("source_url"):
            lines.append(f"   Source: {comp['source_url']}")
    return "\n".join(lines)


def _email_text(ctx: Ctx, project: Project, email: Email) -> str:
    label = EMAIL_LABELS.get(email.kind, email.kind)
    record = data.send_record(ctx.conn, email.id) if email.status == "sent" else None
    if record:
        state = f"sent by {record.sent_by_name} on {s.when(record.sent_at)}"
        to, cc = record.to, record.cc
    else:
        state = STATUS_TEXT.get(email.status, email.status)
        to, cc = (email.to, email.cc) if email.to else (project.to, project.cc)
    return (
        f"{label} (version {email.version}): {state}\n"
        f"To: {', '.join(to) or '(none)'}\n"
        f"CC: {', '.join(cc) or '(none)'}\n"
        f"Subject: {email.subject}\n\n{email.body}"
    ) + s.club_facts(email.based_on.get("club_sources"), "email")  # FR-KB-02


def _versions(ctx: Ctx, project: Project, kind: str) -> list[StageOutput] | list[Email]:
    kind = filing.SOURCE.get(kind, kind)
    if kind in OUTPUT_KINDS:
        return data.output_versions(ctx.conn, project.id, kind)
    return data.list_emails(ctx.conn, project.id, kind)


async def on_document(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """One document: the latest version, or the version asked for."""
    kind = args[0] if args else ""
    if kind not in LABELS:
        return [screen(s.STALE)]
    versions = _versions(ctx, project, kind)
    if not versions:
        return [screen(NO_DOCUMENTS, [btn(s.BACK_TO_DOCUMENTS, s.DOCS, project.id)])]
    chosen = versions[-1]
    if len(args) > 1:
        match = [v for v in versions if str(v.version) == args[1]]
        if not match:
            return [screen(s.STALE)]
        chosen = match[0]
    older = ""
    if chosen is not versions[-1]:
        older = f"(Older version {chosen.version} of {len(versions)})\n\n"
    rows = []
    if len(versions) > 1:
        rows.append([btn(s.OLDER_VERSIONS, s.DOC_VERSIONS, project.id, kind)])
    rows.append([btn(s.BACK_TO_DOCUMENTS, s.DOCS, project.id)])
    if kind in filing.SOURCE:
        return [await filing.file_screen(ctx, project, chosen, kind, *rows, intro=older)]
    if kind in OUTPUT_KINDS:
        text = _output_text(project, chosen)
    else:
        text = _email_text(ctx, project, chosen)
    return [screen(older + text, *rows)]


async def on_versions(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Every version of one document, newest first; tap one to see it."""
    kind = args[0] if args else ""
    if kind not in LABELS:
        return [screen(s.STALE)]
    versions = _versions(ctx, project, kind)
    rows = []
    for v in reversed(versions):
        when = s.when(v.created_at)
        if isinstance(v, Email):
            state = "sent" if v.status == "sent" else v.status
            label = f"Version {v.version} ({state}, {when})"
        else:
            label = f"Version {v.version} ({when})"
        rows.append([btn(label, s.DOC, project.id, kind, v.version)])
    rows.append([btn(s.BACK_TO_DOCUMENTS, s.DOCS, project.id)])
    return [screen(f"{LABELS[kind]}: all versions (newest first). All are kept.", *rows)]
