"""Files for a project: the one-page brief PDF and the meeting notes PDF (FR-BRF-02,
FR-PIT-06), and where every generated file is kept (TR-15).

One folder per project: data/briefs/<project_id>/ and data/decks/<project_id>/. Each
version is its own file and is never overwritten. The .pptx deck is in tools/deck.py.
Everything here is sync: call it with asyncio.to_thread.
"""

from __future__ import annotations

import os
import re
import shutil
import unicodedata
from collections.abc import Callable
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

BRIEFS = "briefs"
DECKS = "decks"
NOT_SURE = "[not sure]"
_RED = HexColor("#70020F")  # the club template's dark red
_GREY = HexColor("#555555")
_SYMBOLS = str.maketrans({"→": "->", "←": "<-", "≥": ">=", "≤": "<=", "−": "-", "‑": "-"})


# --- Names and folders ---


def slug(company: str | None) -> str:
    """Lowercase letters, digits and hyphens only, e.g. "GetGo Pte Ltd" -> getgo-pte-ltd."""
    plain = unicodedata.normalize("NFKD", company or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:60].strip("-") or "company"


def brief_path(data_dir: Path, project_id: int, company: str | None, version: int) -> Path:
    return data_dir / BRIEFS / str(project_id) / f"{slug(company)}_brief_v{version}.pdf"


def deck_path(data_dir: Path, project_id: int, company: str | None, version: int) -> Path:
    return data_dir / DECKS / str(project_id) / f"{slug(company)}_deck_v{version}.pptx"


def outline_path(data_dir: Path, project_id: int, company: str | None, version: int) -> Path:
    return data_dir / DECKS / str(project_id) / f"{slug(company)}_deck_v{version}_outline.txt"


def notes_path(data_dir: Path, project_id: int, company: str | None, version: int) -> Path:
    return data_dir / DECKS / str(project_id) / f"{slug(company)}_meeting_notes_v{version}.pdf"


def save_once(path: Path, build: Callable[[], bytes], made_at: str | None = None) -> Path:
    """Write what `build` returns to `path`, unless that version is already saved.

    `made_at`: when the saved output was made (UTC ISO). A file older than that belongs to
    something else, e.g. a project from before the database was reset: it is renamed and
    kept, and a new file is built. Written to a temporary name first, so a failed save
    never leaves half a file.
    """
    stale = False
    if path.is_file():
        changed = path.stat().st_mtime
        stale = made_at is not None and changed < datetime.fromisoformat(made_at).timestamp() - 2
        if not stale:
            return path
    content = build()
    if stale:
        path.rename(path.with_name(f"{path.stem}_old_{int(changed)}{path.suffix}"))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_bytes(content)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def delete_project_files(data_dir: Path, project_id: int) -> None:
    """FR-NAV-03: the company changed, so the old company's files go with its outputs."""
    for kind in (BRIEFS, DECKS):
        folder = data_dir / kind / str(int(project_id))
        if folder.is_dir():
            shutil.rmtree(folder)


# --- PDF helpers ---


def _plain(text: object) -> str:
    """One line of text in the characters the PDF fonts can show."""
    out = []
    for ch in " ".join(str(text or "").split()).translate(_SYMBOLS):
        if unicodedata.category(ch) == "Cc":
            continue
        try:
            ch.encode("cp1252")
            out.append(ch)
        except UnicodeEncodeError:
            base = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
            out.append(base or ("" if unicodedata.category(ch) in ("Mn", "Cf", "So") else "?"))
    return "".join(out)


def _text(value: object) -> str:
    """Ready for a Paragraph: plain and escaped; empty shows [not sure] (FR-RES-01)."""
    return escape(_plain(value) or NOT_SURE)


def _clip(value: object, words: int | None) -> str:
    """At most `words` words, with "..." when something was cut."""
    text = _plain(value)
    if words is None:
        return text
    short = " ".join(text.split()[:words])[: words * 12]
    return text if short == text else short.rstrip(" ,;:.") + "..."


def _styles(size: float) -> dict[str, ParagraphStyle]:
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=size, leading=size * 1.32)
    return {
        "body": body,
        "item": ParagraphStyle("item", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=2),
        "title": ParagraphStyle(
            "title", parent=body, fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=_RED
        ),
        "meta": ParagraphStyle("meta", parent=body, fontSize=10, leading=13, textColor=_GREY),
        "head": ParagraphStyle(
            "head",
            parent=body,
            fontName="Helvetica-Bold",
            fontSize=size + 1.5,
            leading=(size + 1.5) * 1.25,
            textColor=_RED,
            spaceBefore=size * 0.75,
            spaceAfter=2,
            keepWithNext=1,
        ),
    }


def _header(title: str, meta: str, st: dict) -> list:
    return [
        Paragraph(_text(title), st["title"]),
        Paragraph(_text(meta), st["meta"]),
        Spacer(1, 4),
        HRFlowable(width="100%", thickness=1, color=_RED, spaceAfter=2),
    ]


def _items(lines: list[str], st: dict) -> list:
    """Bullet lines; `lines` are already escaped."""
    return [Paragraph(x, st["item"], bulletText="•") for x in lines or [NOT_SURE]]


def _render(story: list, title: str) -> tuple[bytes, int]:
    """(the PDF, its number of pages): A4, 18 mm margins."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=_plain(title),
        author="MLDA @ NTU",
    )
    doc.build(story)
    return buf.getvalue(), doc.page


# --- Brief PDF (FR-BRF-01, FR-BRF-02) ---

PAGE_WORDS = 1200  # more than one A4 page holds at 10 pt

# Tried in order until the brief fits one page: font size, sources, words per text, projects.
# The font never goes below 10 pt; after that the text is shortened instead.
_FITS: tuple[tuple[float, int, int | None, int], ...] = (
    (11, 8, None, 10),
    (10.5, 8, None, 10),
    (10, 8, None, 10),
    (10, 4, None, 10),
    (10, 4, 80, 6),
    (10, 3, 50, 5),
    (10, 2, 30, 4),
    (10, 0, 18, 3),
)


def _source_line(src: dict, words: int | None) -> str:
    """The fact and a short clickable address."""
    url = str(src.get("url") or "").strip()
    parts = urlsplit(url) if url.lower().startswith(("http://", "https://")) else None
    if parts is None:
        return _text(_clip(src.get("fact"), words))
    shown = (parts.netloc.removeprefix("www.") + parts.path).rstrip("/")
    shown = shown if len(shown) <= 60 else shown[:57] + "..."
    link = f'<a href={quoteattr(url)} color="#1F4E9E">{escape(_plain(shown))}</a>'
    return f"{_text(_clip(src.get('fact'), words))}: {link}"


def _brief_story(brief: dict, company: str, meta: str, fit: dict[str, int], plan: tuple) -> list:
    size, max_sources, words, max_projects = plan
    st = _styles(size)
    # A text this long cannot fit the page, so do not lay it out in full: the plan fails
    # and a shorter one (which says "Shortened") is used.
    limit = words or PAGE_WORDS
    align = []
    for a in brief.get("alignment") or []:
        name = str(a.get("portfolio") or "")
        score = f" ({fit[name]}% fit)" if name in fit else ""
        align.append(f"<b>{_text(name)}{score}:</b> {_text(_clip(a.get('how'), limit))}")
    projects = [p for p in brief.get("key_projects") or [] if str(p).strip()]
    sources = brief.get("sources") or []
    story = [
        *_header(f"Company brief: {_clip(company, 12)}", meta, st),
        Paragraph("Industry", st["head"]),
        Paragraph(_text(_clip(brief.get("industry"), limit)), st["body"]),
        Paragraph("What they do", st["head"]),
        Paragraph(_text(_clip(brief.get("what_they_do"), limit)), st["body"]),
        Paragraph("How we align", st["head"]),
        *_items(align, st),
        Paragraph("Key projects", st["head"]),
        *_items([_text(_clip(p, limit)) for p in projects[:max_projects]], st),
        Paragraph("Suggested angle", st["head"]),
        Paragraph(_text(_clip(brief.get("suggested_angle"), limit)), st["body"]),
    ]
    if sources[:max_sources]:
        story.append(Paragraph("Sources", st["head"]))
        story += _items([_source_line(x, limit) for x in sources[:max_sources]], st)
    if words is not None or len(sources) > max_sources or len(projects) > max_projects:
        story += [
            Spacer(1, 6),
            Paragraph("Shortened to fit one page. The full brief text is in BDBot.", st["meta"]),
        ]
    return story


def brief_pdf(
    brief: dict, *, company: str, project_id: int, version: int, date: str, fit: dict[str, int]
) -> bytes:
    """The one-page brief (FR-BRF-01). `fit`: portfolio -> score from the saved ranking."""
    meta = f"{date}  |  Project {project_id}  |  Version {version}"
    for plan in _FITS:
        content, pages = _render(_brief_story(brief, company, meta, fit, plan), company)
        if pages == 1:
            return content
    raise ValueError("the brief does not fit on one page")


# --- Meeting notes PDF (FR-PIT-06) ---


def meeting_notes_pdf(
    deck: dict,
    headings: list[str],
    *,
    company: str,
    project_id: int,
    version: int,
    date: str,
) -> bytes:
    """Agenda, talking points and what each slide covers. `headings`: one per slide."""
    st = _styles(10.5)
    agenda = deck.get("agenda") or []
    total = sum(m for a in agenda if isinstance(m := a.get("minutes"), int))
    story = [
        *_header(
            f"Meeting notes: {_clip(company, 12)}",
            f"{date}  |  Project {project_id}  |  Made from deck version {version}",
            st,
        ),
        Paragraph(f"Agenda ({total} min)" if total else "Agenda", st["head"]),
        *_items([f"{_text(a.get('item'))} ({_text(a.get('minutes'))} min)" for a in agenda], st),
        Paragraph("Talking points", st["head"]),
        *_items([_text(t) for t in deck.get("talking_points") or []], st),
        Paragraph("What each slide covers", st["head"]),
    ]
    for heading, slide in zip(headings, deck.get("slides") or [], strict=True):
        story.append(
            Paragraph(f"<b>{_text(heading)}</b><br/>{_text(slide.get('summary'))}", st["item"])
        )
        story.append(Spacer(1, 3))
    return _render(story, f"Meeting notes: {company}")[0]
