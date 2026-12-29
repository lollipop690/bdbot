"""Club knowledge: read club_materials/, cut it into tagged chunks, index and search it
(TR-09, FR-KB-01 to FR-KB-04).

Tags: portfolio comes from a heading (or slide or page title) that starts with a portfolio
name, date from the file name, type from the subfolder. club_materials/tags.json can set
any tag for a file: {"catalogue.pdf": {"type": "catalogue", "date": "2026", "partner": ""}}
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from agents.matcher import PORTFOLIOS
from storage.vector import Chunk, VectorStore
from tools.embeddings import EmbeddingError, VoyageEmbedder, rough_tokens

log = logging.getLogger(__name__)

TAGS_FILE = "tags.json"
TAGS = ("portfolio", "partner", "date", "type")
MAX_TOKENS = 800  # TR-09: chunks of 500-800 tokens; a short portfolio section stays alone
MAX_CHARS = MAX_TOKENS * 4
MAX_DESCRIPTION = 3000  # characters per portfolio in a prompt
TO_ADD = "[to add]"  # FR-KB-04
SEARCH_LIMIT = 5

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_DATE = re.compile(r"(?<!\d)(20\d\d(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?)(?!\d)")


class KnowledgeError(Exception):
    """The club files cannot be used. The message says what to fix."""


@dataclass(frozen=True)
class Section:
    title: str
    portfolio: str
    text: str


@dataclass
class Report:
    """What a re-index did."""

    files: dict[str, int] = field(default_factory=dict)  # file -> chunks
    skipped: dict[str, str] = field(default_factory=dict)  # file -> why

    @property
    def chunks(self) -> int:
        return sum(self.files.values())


def portfolio_in(title: str) -> str:
    """The portfolio a heading starts with ("Projects (catalogue: ...)"), or ""."""
    head = re.split(r"[(:|\u2013\u2014-]", title, maxsplit=1)[0].strip().lower()
    return next((p for p in PORTFOLIOS if p.lower() == head), "")


# --- read files ---


def _text_sections(text: str) -> list[Section]:
    """Split Markdown at headings. A sub-heading keeps the portfolio of the one above it."""
    sections: list[Section] = []
    above: list[tuple[int, str]] = []  # (heading level, portfolio)
    title, portfolio, lines, fenced = "", "", [], False

    def close() -> None:
        body = "\n".join(lines).strip()
        if body:
            sections.append(Section(title, portfolio, body))

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        match = None if fenced else _HEADING.match(line)
        if not match:
            lines.append(line)
            continue
        close()
        level, title, lines = len(match[1]), match[2], []
        above = [a for a in above if a[0] < level]
        portfolio = portfolio_in(title) or (above[-1][1] if above else "")
        above.append((level, portfolio))
    close()
    return sections


def _page(label: str, text: str) -> Section:
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    return Section(label, portfolio_in(first), text.strip())


def _read_text(path: Path) -> list[Section]:
    return _text_sections(path.read_text(encoding="utf-8-sig"))


def _read_pdf(path: Path) -> list[Section]:
    from pypdf import PdfReader

    pages = [page.extract_text() or "" for page in PdfReader(path).pages]
    return [_page(f"page {i}", t) for i, t in enumerate(pages, start=1) if t.strip()]


def _shape_text(shapes) -> list[str]:
    out: list[str] = []
    for shape in shapes:
        if hasattr(shape, "shapes"):  # a group
            out += _shape_text(shape.shapes)
        elif getattr(shape, "has_table", False):
            out += [" | ".join(c.text for c in row.cells) for row in shape.table.rows]
        elif shape.has_text_frame and shape.text_frame.text.strip():
            out.append(shape.text_frame.text)
    return out


def _read_pptx(path: Path) -> list[Section]:
    from pptx import Presentation

    out = []
    for i, slide in enumerate(Presentation(path).slides, start=1):
        text = "\n".join(_shape_text(slide.shapes))
        if text.strip():
            out.append(_page(f"slide {i}", text))
    return out


READERS: dict[str, Callable[[Path], list[Section]]] = {
    ".md": _read_text,
    ".txt": _read_text,
    ".pdf": _read_pdf,
    ".pptx": _read_pptx,
}


def club_files(folder: Path) -> list[Path]:
    """Every file in club_materials/ except hidden ones and tags.json."""
    if not folder.is_dir():
        return []
    return sorted(
        p
        for p in folder.rglob("*")
        if p.is_file()
        and p != folder / TAGS_FILE
        and not any(part.startswith((".", "~$")) for part in p.relative_to(folder).parts)
    )


def load_tags(folder: Path) -> dict[str, dict[str, str]]:
    path = folder / TAGS_FILE
    if not path.is_file():
        return {}
    try:
        tags = json.loads(path.read_text(encoding="utf-8-sig"))
        ok = all(
            set(t) <= set(TAGS) and all(isinstance(v, str) for v in t.values())
            for t in tags.values()
        )
    except (ValueError, AttributeError, TypeError):
        ok = False
    if not ok:
        raise KnowledgeError(
            f"{TAGS_FILE} must be a JSON object of files, each with text values for "
            f"{', '.join(TAGS)} only."
        )
    for name, t in tags.items():
        if t.get("portfolio") and t["portfolio"] not in PORTFOLIOS:
            raise KnowledgeError(
                f"{TAGS_FILE}: the portfolio of {name} must be one of {', '.join(PORTFOLIOS)}."
            )
    return tags


# --- cut into chunks ---


def _split(text: str) -> list[str]:
    """Pieces of at most MAX_TOKENS, cut at a paragraph, line, sentence or space."""
    pieces = []
    text = text.strip()
    while len(text) > MAX_CHARS:
        cut = next(
            (
                at + len(mark)
                for mark in ("\n\n", "\n", ". ", " ")
                if (at := text.rfind(mark, MAX_CHARS // 2, MAX_CHARS - len(mark))) > 0
            ),
            MAX_CHARS,
        )
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    return [*pieces, text] if text else pieces


def chunk_sections(sections: list[Section], base: Chunk) -> list[Chunk]:
    """Join neighbouring sections with the same portfolio up to MAX_TOKENS; split long ones."""
    chunks: list[Chunk] = []
    for sec in sections:
        portfolio = sec.portfolio or base.portfolio
        body = f"{sec.title}\n{sec.text}" if sec.title else sec.text
        for piece in _split(body):
            last = chunks[-1] if chunks else None
            if (
                last
                and last.portfolio == portfolio
                and rough_tokens(last.text) + rough_tokens(piece) < MAX_TOKENS
            ):
                titles = last.section.split("; ") if last.section else []
                if sec.title and sec.title not in titles:
                    titles.append(sec.title)
                chunks[-1] = replace(
                    last, text=f"{last.text}\n\n{piece}", section="; ".join(titles)
                )
            else:
                chunks.append(replace(base, text=piece, section=sec.title, portfolio=portfolio))
    return chunks


def read_chunks(folder: Path) -> tuple[list[Chunk], Report]:
    """Every readable club file as tagged chunks; a bad file is skipped, not fatal."""
    tags, report, chunks = load_tags(folder), Report(), []
    for path in club_files(folder):
        rel = path.relative_to(folder)
        name = rel.as_posix()
        reader = READERS.get(path.suffix.lower())
        if reader is None:
            report.skipped[name] = f"only {', '.join(READERS)} files can be read"
            continue
        try:
            sections = reader(path)
        except Exception as exc:  # noqa: BLE001 (damaged or locked files fail in many ways)
            log.warning("could not read %s: %s", name, type(exc).__name__)
            report.skipped[name] = "the file is damaged, locked or not UTF-8 text"
            continue
        if not sections:
            report.skipped[name] = "no text found (a scan or pictures only?)"
            continue
        date = _DATE.search(path.stem)
        base = Chunk(
            text="",
            file=name,
            date=date[1] if date else "",
            type=rel.parts[0] if len(rel.parts) > 1 else "",
        )
        made = chunk_sections(sections, replace(base, **tags.get(name, {})))
        report.files[name] = len(made)
        chunks += made
    return chunks, report


def reindex(folder: Path, store: VectorStore, embedder: VoyageEmbedder) -> Report:
    """Rebuild the index from the files (FR-KB-04). On an error the old index stays."""
    chunks, report = read_chunks(folder)
    vectors = embedder.documents([c.text for c in chunks]) if chunks else []
    store.replace_all(chunks, vectors, embedder.model)
    return report


# --- used by the agents ---


class ClubKnowledge:
    """What the agent runner may ask for: descriptions, file names and searches."""

    def __init__(self, folder: Path, store: VectorStore, embedder: VoyageEmbedder | None):
        self.folder = folder
        self.store = store
        self.embedder = embedder

    async def ready(self) -> bool:
        """True when there is a key and an index to search."""
        if self.embedder is None:
            return False
        try:
            return await asyncio.to_thread(self.store.model) is not None
        except Exception as exc:  # noqa: BLE001 (a broken index must not stop a draft)
            log.warning("the club index cannot be read: %s", type(exc).__name__)
            return False

    async def files(self) -> set[str]:
        return await asyncio.to_thread(
            lambda: {p.relative_to(self.folder).as_posix() for p in club_files(self.folder)}
        )

    async def portfolio_descriptions(self) -> list[dict]:
        """FR-KB-01: the four descriptions, read from the text files' portfolio headings.
        FR-KB-04: "[to add]" when no file has one. Works without a Voyage key."""
        return await asyncio.to_thread(self._descriptions)

    def _descriptions(self) -> list[dict]:
        found: dict[str, dict] = {}
        for path in club_files(self.folder):
            if READERS.get(path.suffix.lower()) is not _read_text:
                continue
            try:
                sections = _read_text(path)
            except (OSError, ValueError):
                continue
            name = path.relative_to(self.folder).as_posix()
            for p in PORTFOLIOS:
                text = "\n\n".join(s.text for s in sections if s.portfolio == p)
                if text and p not in found:
                    found[p] = {"portfolio": p, "description": text[:MAX_DESCRIPTION], "file": name}
        return [
            found.get(p, {"portfolio": p, "description": TO_ADD, "file": None}) for p in PORTFOLIOS
        ]

    async def search_club_knowledge(self, query: str, portfolio: str | None = None) -> list[dict]:
        """TR-09, FR-KB-02: the best matching pieces, each with its source file."""
        if portfolio and portfolio not in PORTFOLIOS:
            raise KnowledgeError(f"portfolio must be one of: {', '.join(PORTFOLIOS)}")
        if self.embedder is None:
            raise KnowledgeError("club search is not set up")
        return await asyncio.to_thread(self._search, query, portfolio)

    def _search(self, query: str, portfolio: str | None) -> list[dict]:
        model = self.store.model()
        if model is None:
            return []
        try:
            vector = self.embedder.query(query, model)
        except EmbeddingError as err:
            raise KnowledgeError(str(err)) from None
        hits = self.store.search(vector, SEARCH_LIMIT, portfolio)
        return [
            {k: v for k, v in vars(c).items() if v}  # untagged fields are left out
            for c in hits
            if (self.folder / c.file).is_file()  # deleted since the last re-index
        ]
