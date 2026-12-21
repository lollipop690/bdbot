"""The .pptx deck made from the club template (FR-PIT-01, FR-PIT-03)."""

from __future__ import annotations

import copy
import json
from io import BytesIO
from pathlib import Path

import pytest
from pptx import Presentation

from tools import deck as d

FIXTURE = Path(__file__).parent.parent / "fixtures" / "agents" / "build_deck.json"
PAIR = {"title": "Short title", "text": "A short text."}
ALL_TYPES = [
    {
        "type": "title",
        "portfolio": "HACKATHONS",
        "company": "GETGO TECHNOLOGIES",
        "value_proposition": "Smarter car sharing",
    },
    {"type": "about", "points": [PAIR] * 3},
    {"type": "points", "portfolio": "HACKATHONS", "heading": "THE IDEA", "points": ["A", "B", "C"]},
    {"type": "paragraphs", "portfolio": "PROJECTS", "heading": "WHY", "paragraphs": ["P1", "P2"]},
    {"type": "section", "title": "PAST WORK", "subtitle": "What we did"},
    {
        "type": "project_mentorship",
        "project_name": "Vision",
        "partner": "Acme",
        "built": "A model",
        "result": "It works",
        "mentorship": "Weekly calls",
    },
    {
        "type": "project_funding",
        "title": "AWARD",
        "project_team": "Vision | Team A",
        "built": "A model",
        "result": "It works",
        "funding": "A grant",
    },
    {"type": "process", "title": "How it runs", "steps": [PAIR] * 4},
    {"type": "timeline", "title": "TIMELINE", "summary_line": "Five stages", "stages": [PAIR] * 5},
    {"type": "thank_you", "phone": "1", "email": "a@example.com", "address": "NTU", "year": "2027"},
]
for n, sl in enumerate(ALL_TYPES, start=1):
    sl.update(number=n, summary=f"S{n}", notes=f"Say this on {n}.")


@pytest.fixture(scope="module")
def template():
    return Presentation(str(d.TEMPLATE))


@pytest.fixture(scope="module")
def built():
    return Presentation(BytesIO(d.build_deck({"slides": ALL_TYPES}, company="GetGo")))


def text_of(slide) -> str:
    return "\n".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)


def test_one_slide_each_in_order_with_its_text__FR_PIT_03(built):
    assert len(built.slides) == 10
    for slide, item in zip(built.slides, ALL_TYPES, strict=True):
        text = text_of(slide)
        for value in d.slide_texts(item).values():
            assert value in text


def test_no_template_text_is_left__FR_PIT_03(built):
    for slide, item in zip(built.slides, ALL_TYPES, strict=True):
        for old in d.slide_texts(item):
            assert old not in text_of(slide)
        assert "[" not in text_of(slide)


def test_design_is_kept__FR_PIT_01(built, template):
    """Same shapes, places, background and pictures as the template slide."""
    for new, old in zip(built.slides, template.slides, strict=True):
        places = [(s.name, s.left, s.top, s.width, s.height) for s in new.shapes]
        assert places == [(s.name, s.left, s.top, s.width, s.height) for s in old.shapes]
        assert (new._element.cSld.bg is None) == (old._element.cSld.bg is None)

        def pictures(slide):
            """The bytes behind each r:embed, in drawing order."""
            return [
                slide.part.related_part(v).blob
                for el in slide._element.iter()
                for k, v in el.attrib.items()
                if k.endswith("}embed")
            ]

        assert pictures(new) == pictures(old)


def test_notes_are_speaker_notes__FR_PIT_01(built):
    notes = [s.notes_slide.notes_text_frame.text for s in built.slides]
    assert notes == [x["notes"] for x in ALL_TYPES]


def test_fixture_deck_repeats_a_type_and_shows_placeholders__FR_PIT_01():
    deck = json.loads(FIXTURE.read_text())
    prs = Presentation(BytesIO(d.build_deck(deck, company="Kestrel")))
    assert len(prs.slides) == len(deck["slides"])
    assert "HACKATHONS" in text_of(prs.slides[2]) and "PROJECTS" in text_of(prs.slides[3])
    assert "[placeholder: phone]" in text_of(prs.slides[6])


def test_template_text_is_never_shrunk(template):
    prs = Presentation(str(d.TEMPLATE))
    for slide in prs.slides:
        shapes = list(slide.shapes)
        for s in shapes:
            if s.has_text_frame and (
                "[" in s.text_frame.text or s.text_frame.text == "COMPANY NAME"
            ):
                assert d.fit_text(s, shapes, prs.slide_height) == 1.0, s.text_frame.text


def _size(slide, text: str) -> float:
    for s in slide.shapes:
        if s.has_text_frame and s.text_frame.text.strip() == text:
            return s.text_frame.paragraphs[0].runs[0].font.size.pt
    raise AssertionError(text)


def test_long_company_name_is_made_smaller_to_fit():
    def size(name: str) -> float:
        item = {**ALL_TYPES[0], "company": name}
        prs = Presentation(BytesIO(d.build_deck({"slides": [item]}, company=name)))
        return _size(prs.slides[0], name)

    assert size("GRAB") == pytest.approx(190, abs=1)
    assert 80 < size("GETGO TECHNOLOGIES") < 150
    assert size("智能科技有限公司新加坡") < 190  # no spaces: must still fit


def test_text_that_looks_like_template_text_is_not_replaced_twice():
    item = {**ALL_TYPES[2], "points": ["[Point 2]", "B\x0b\x00&<x>", "C"]}
    prs = Presentation(BytesIO(d.build_deck({"slides": [item]}, company="A")))
    assert "[Point 2]" in text_of(prs.slides[0]) and "B&<x>" in text_of(prs.slides[0])


def test_missing_template_says_so__FR_PIT_03(tmp_path):
    with pytest.raises(d.DeckError, match="template is missing"):
        d.build_deck({"slides": ALL_TYPES}, company="A", template=tmp_path / "no.pptx")


def test_changed_template_says_which_text_is_gone__FR_PIT_03(tmp_path):
    prs = Presentation(str(d.TEMPLATE))
    for s in prs.slides[4].shapes:
        if s.has_text_frame and s.text_frame.text == "[SUBTITLE]":
            s.text_frame.paragraphs[0].runs[0].text = "Something else"
    path = tmp_path / "t.pptx"
    prs.save(str(path))
    with pytest.raises(d.DeckError, match=r"no \[SUBTITLE\] text for slide 5"):
        d.build_deck({"slides": ALL_TYPES[4:5]}, company="A", template=path)


@pytest.mark.parametrize(
    "change", [{"type": "unknown"}, {"type": "points", "points": ["only one"]}]
)
def test_bad_slide_is_refused(change):
    slide = {**copy.deepcopy(ALL_TYPES[2]), **change}
    with pytest.raises(d.DeckError, match="slide 3"):
        d.build_deck({"slides": [slide]}, company="A")
