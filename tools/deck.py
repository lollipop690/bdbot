"""The pitch deck .pptx, made from Keane's club template (FR-PIT-01, FR-PIT-03).

For each slide the Deck Builder wrote (runtime/schemas/deck.json), the template slide of
its type is copied with its design, then its [bracket] texts are replaced. Text that would
not fit its box is made smaller; nothing else about the design changes. Sync: call it with
asyncio.to_thread.
"""

from __future__ import annotations

import copy
import math
import re
from io import BytesIO
from pathlib import Path

from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.slide import Slide
from reportlab.pdfbase.pdfmetrics import stringWidth

from config import ROOT

TEMPLATE = ROOT / "templates" / "slide template" / "MLDA_deck_template.pptx"

# The template's slides, in order: one per slide type.
TYPES = (
    "title",
    "about",
    "points",
    "paragraphs",
    "section",
    "project_mentorship",
    "project_funding",
    "process",
    "timeline",
    "thank_you",
)

EMU_PER_PT = 12700
BOTTOM_MARGIN = 274320  # 0.3 inch
MIN_SCALE = 0.25
# Average width of the template's fonts compared with a font whose widths are known.
_WIDTHS = {
    "Anton": ("Helvetica-Bold", 0.70),
    "Open Sans": ("Helvetica", 1.08),
    "Open Sans Bold Italics": ("Helvetica-Bold", 0.97),
    "Arimo Bold": ("Helvetica-Bold", 1.0),
}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]")


class DeckError(Exception):
    """The deck cannot be built. The message is safe to show in Telegram."""


# --- Which text goes where ---


def _pairs(slide: dict, key: str, count: int) -> list[dict]:
    items = slide.get(key) or []
    if len(items) != count:
        raise DeckError(f"slide {slide.get('number')} needs {count} {key}, it has {len(items)}")
    return items


def slide_texts(slide: dict) -> dict[str, str]:
    """Template text -> new text, for one typed slide."""
    get = slide.get
    kind = get("type")
    if kind == "title":
        out = {
            "[PORTFOLIO]": get("portfolio"),
            "COMPANY NAME": get("company"),
            "[One-line value proposition for the company]": get("value_proposition"),
        }
    elif kind == "about":
        out = {}
        for i, p in enumerate(_pairs(slide, "points", 3), start=1):
            out[f"[Point {i} title]"] = p.get("title")
            out[f"[Point {i}: 2-3 sentences]"] = p.get("text")
    elif kind == "points":
        out = {"[PORTFOLIO]": get("portfolio"), "[HEADING]": get("heading")}
        out |= {f"[Point {i}]": p for i, p in enumerate(_pairs(slide, "points", 3), start=1)}
    elif kind == "paragraphs":
        out = {"[PORTFOLIO]": get("portfolio"), "[HEADING]": get("heading")}
        out |= {
            f"[Paragraph {i}]": p for i, p in enumerate(_pairs(slide, "paragraphs", 2), start=1)
        }
    elif kind == "section":
        out = {"[SECTION TITLE]": get("title"), "[SUBTITLE]": get("subtitle")}
    elif kind == "project_mentorship":
        out = {
            "[Project name]": get("project_name"),
            "[Partner / track]": get("partner"),
            "[What was built]": get("built"),
            "[Result]": get("result"),
            "[Mentorship / support]": get("mentorship"),
        }
    elif kind == "project_funding":
        out = {
            "[TITLE]": get("title"),
            "[Project name | Team]": get("project_team"),
            "[What was built]": get("built"),
            "[Result]": get("result"),
            "[Funding / award details]": get("funding"),
        }
    elif kind == "process":
        out = {"[Process Title]": get("title")}
        for i, p in enumerate(_pairs(slide, "steps", 4), start=1):
            out[f"[Step {i} title]"] = p.get("title")
            out[f"[Step {i} description]"] = p.get("text")
    elif kind == "timeline":
        out = {"[TIMELINE TITLE]": get("title"), "[One-line summary]": get("summary_line")}
        for i, p in enumerate(_pairs(slide, "stages", 5), start=1):
            out[f"[Stage {i}]"] = p.get("title")
            out[f"[Stage {i} description]"] = p.get("text")
    elif kind == "thank_you":
        out = {
            "[Phone]": get("phone"),
            "[Email]": get("email"),
            "[Address]": get("address"),
            "[Year]": get("year"),
        }
    else:
        raise DeckError(f"slide {get('number')} has an unknown type: {kind}")
    return {k: " ".join(_CONTROL.sub("", str(v or "")).split()) for k, v in out.items()}


# --- Copying a template slide ---


def _copy_slide(prs, source):
    """A new last slide with the source's background, shapes and pictures."""
    new = prs.slides.add_slide(source.slide_layout)
    ids = {}
    for rel in source.part.rels.values():
        if rel.reltype in (RT.SLIDE_LAYOUT, RT.NOTES_SLIDE):
            continue
        if rel.is_external:
            ids[rel.rId] = new.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
        else:
            ids[rel.rId] = new.part.relate_to(rel.target_part, rel.reltype)
    c_sld = copy.deepcopy(source._element.cSld)
    prefix = qn("r:id").removesuffix("id")  # every r:... attribute points at a relationship
    for el in c_sld.iter():
        for name, value in el.attrib.items():
            if name.startswith(prefix) and value in ids:
                el.set(name, ids[value])
    new._element.replace(new._element.cSld, c_sld)
    # A new proxy: `new` remembers the shapes it had before the copy.
    return Slide(new._element, new.part)


def _drop_first_slides(prs, count: int) -> None:
    """Remove the template's own slides; the copies stay."""
    ids = prs.slides._sldIdLst
    for sld_id in list(ids)[:count]:
        prs.part.drop_rel(sld_id.rId)
        ids.remove(sld_id)


# --- Fitting text into its box ---


def _line_width(text: str, font: str, size: float, spacing: float) -> float:
    base, factor = _WIDTHS.get(font, ("Helvetica", 1.0))
    # Letters outside Latin script (e.g. Chinese) are about as wide as they are tall.
    wide = sum(1 for ch in text if ord(ch) > 0x2E7F)
    latin = "".join(ch for ch in text if ord(ch) <= 0xFF)
    return stringWidth(latin, base, size) * factor + wide * size + spacing * len(text)


def _lines(text: str, font: str, size: float, spacing: float, width: float) -> float:
    """How many lines `text` takes at `width` points; infinity if a word is too wide."""
    lines, current = 1, ""
    for word in text.split():
        if _line_width(word, font, size, spacing) > width:
            return math.inf
        joined = f"{current} {word}".strip()
        if current and _line_width(joined, font, size, spacing) > width:
            lines, current = lines + 1, word
        else:
            current = joined
    return lines


def _room(shape, shapes, slide_height: int) -> tuple[float, float]:
    """(width, height) in points the text may use: up to the next shape or the slide's edge."""
    left, top, width = shape.left, shape.top, shape.width
    bottom = slide_height - BOTTOM_MARGIN
    for other in shapes:
        if other._element is shape._element:
            continue
        o_right, o_bottom = other.left + other.width, other.top + other.height
        beside = other.top < top + shape.height and o_bottom > top
        if beside and other.left > left + shape.width / 2:
            width = min(width, other.left - left)
        below = other.top > top + shape.height / 2
        if below and other.left < left + shape.width and o_right > left:
            bottom = min(bottom, other.top)
    return width / EMU_PER_PT, max(bottom - top, 0) / EMU_PER_PT


def _fits(shape, scale: float, width: float, height: float) -> bool:
    used, size = 0.0, 18.0
    for p in shape.text_frame.paragraphs:
        run = p.runs[0] if p.runs else None
        font = (run.font.name if run is not None else None) or ""
        if run is not None and run.font.size is not None:
            size = run.font.size.pt
        spacing = int(run._r.get_or_add_rPr().get("spc", 0)) / 100 if run is not None else 0.0
        p_pr = p._p.pPr
        indent = int(p_pr.get("marL", 0)) / EMU_PER_PT if p_pr is not None else 0.0
        fixed = p._p.find(f".//{qn('a:lnSpc')}/{qn('a:spcPts')}")
        leading = int(fixed.get("val")) / 100 if fixed is not None else size * 1.2
        text = "".join(r.text for r in p.runs)
        used += _lines(text, font, size * scale, spacing * scale, width - indent) * leading * scale
    # The last line may touch the edge: half a point of tolerance.
    return used <= height + 0.5


def _shrink(shape, scale: float) -> None:
    """Make the text smaller, with its line and letter spacing."""
    body = shape._element.txBody
    for tag in ("a:rPr", "a:endParaRPr"):
        for el in body.iter(qn(tag)):
            for name in ("sz", "spc"):
                if el.get(name):
                    el.set(name, str(round(int(el.get(name)) * scale)))
    for el in body.iter(qn("a:spcPts")):
        el.set("val", str(round(int(el.get("val")) * scale)))


def fit_text(shape, shapes, slide_height: int) -> float:
    """Shrink the text only if it would not fit; returns the scale used."""
    width, height = _room(shape, shapes, slide_height)
    height = max(height, shape.height / EMU_PER_PT)
    scale = 1.0
    while scale > MIN_SCALE and not _fits(shape, scale, width, height):
        scale = round(scale - 0.02, 2)
    if scale < 1.0:
        _shrink(shape, scale)
    return scale


def _fill(slide, texts: dict[str, str], number: object, slide_height: int) -> None:
    pattern = re.compile("|".join(re.escape(k) for k in sorted(texts, key=len, reverse=True)))
    found, changed = set(), []
    shapes = list(slide.shapes)
    for shape in shapes:
        if not shape.has_text_frame:
            continue
        hit = False
        for p in shape.text_frame.paragraphs:
            for run in p.runs:
                keys = pattern.findall(run.text)
                if keys:
                    run.text = pattern.sub(lambda m: texts[m.group()], run.text)
                    found.update(keys)
                    hit = True
        if hit:
            changed.append(shape)
    missing = sorted(set(texts) - found)
    if missing:
        raise DeckError(f"the club template has no {missing[0]} text for slide {number}")
    for shape in changed:
        fit_text(shape, shapes, slide_height)


def build_deck(deck: dict, *, company: str, template: Path | None = None) -> bytes:
    """The whole deck as .pptx bytes; speaker notes come from each slide's `notes`."""
    template = template or TEMPLATE
    if not template.is_file():
        raise DeckError(f"the club template is missing (templates/{template.parent.name}/)")
    prs = Presentation(str(template))
    sources = list(prs.slides)
    if len(sources) != len(TYPES):
        raise DeckError(f"the club template must have {len(TYPES)} slides, it has {len(sources)}")
    by_type = dict(zip(TYPES, sources, strict=True))
    slides = deck.get("slides") or []
    if not slides:
        raise DeckError("the deck has no slides")
    for item in slides:
        texts = slide_texts(item)
        slide = _copy_slide(prs, by_type[item["type"]])
        _fill(slide, texts, item.get("number"), prs.slide_height)
        notes = _CONTROL.sub("", str(item.get("notes") or ""))
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    _drop_first_slides(prs, len(sources))
    prs.core_properties.title = f"MLDA x {_CONTROL.sub('', company)}"[:200]
    buf = BytesIO()
    prs.save(buf)
    return buf.getvalue()
