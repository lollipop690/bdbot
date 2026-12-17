"""The owner's email sign-off, added by code to every sent email (FR-GML-09).

The AI writes the body up to "Best regards,". This module reads Keane's sign-off
from templates/email signoffs/email_signoff.html, points each image at an inline
attachment (cid:) and makes a plain-text copy for the text part of the email.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from config import ROOT

log = logging.getLogger(__name__)

SIGNOFF_DIR = ROOT / "templates" / "email signoffs"
SIGNOFF_FILE = "email_signoff.html"
_FONT = "font-family:Aptos, Calibri, Arial, sans-serif; font-size:12pt; color:#000000;"
_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.IGNORECASE | re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_IMG_SRC = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")', re.IGNORECASE)


@dataclass(frozen=True)
class InlineImage:
    cid: str  # without the angle brackets
    filename: str
    data: bytes = field(repr=False)
    subtype: str = "png"


@dataclass(frozen=True)
class Signoff:
    html: str  # an HTML fragment, images as cid:
    text: str  # the same sign-off as plain text
    images: tuple[InlineImage, ...] = ()


class _Text(HTMLParser):
    """The visible text of the sign-off, one line per paragraph or line break."""

    BREAKS = frozenset({"p", "br", "tr", "div"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BREAKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BREAKS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def text(self) -> str:
        lines = ("".join(self.parts)).replace("\xa0", " ").split("\n")
        return "\n".join(" ".join(ln.split()) for ln in lines if ln.strip())


def html_to_text(fragment: str) -> str:
    parser = _Text()
    parser.feed(fragment)
    return parser.text()


def load_signoff(folder: Path = SIGNOFF_DIR) -> Signoff | None:
    """The sign-off, or None if the file is missing (the email then goes as plain text)."""
    path = folder / SIGNOFF_FILE
    if not path.is_file():
        log.warning("sign-off file not found: %s", path)
        return None
    raw = path.read_text(encoding="utf-8")
    match = _BODY.search(raw)
    fragment = _COMMENT.sub("", match.group(1) if match else raw).strip()
    images: dict[str, InlineImage] = {}

    def inline(m: re.Match) -> str:
        name = Path(m.group(2)).name  # "email_signoff_images/x.png" -> folder/x.png
        file = folder / name
        if m.group(2).startswith(("http://", "https://", "cid:")) or not file.is_file():
            if not m.group(2).startswith(("http://", "https://", "cid:")):
                log.warning("sign-off image not found: %s", name)
            return m.group(0)
        if name not in images:
            cid = f"signoff-{re.sub(r'[^A-Za-z0-9.-]', '-', name)}@bdbot"
            subtype = file.suffix.lstrip(".").lower().replace("jpg", "jpeg") or "png"
            images[name] = InlineImage(cid, name, file.read_bytes(), subtype)
        return f"{m.group(1)}cid:{images[name].cid}{m.group(3)}"

    fragment = _IMG_SRC.sub(inline, fragment)
    return Signoff(html=fragment, text=html_to_text(fragment), images=tuple(images.values()))


def body_html(body: str) -> str:
    """The plain-text body as HTML paragraphs (blank line = new paragraph)."""
    paragraphs = [p for p in re.split(r"\n\s*\n", body.strip()) if p.strip()]
    inner = "".join(
        f'<p style="margin:0 0 12pt 0;">{html.escape(p).replace(chr(10), "<br>")}</p>'
        for p in paragraphs
    )
    return f'<div style="{_FONT}">{inner}</div>'


def full_html(body: str, signoff: Signoff) -> str:
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head>'
        f'<body style="margin:0;">{body_html(body)}{signoff.html}</body></html>'
    )


def full_text(body: str, signoff: Signoff | None) -> str:
    return f"{body.rstrip()}\n{signoff.text}" if signoff else body
