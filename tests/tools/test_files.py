"""The brief PDF, the meeting notes PDF, and where files are kept."""

from __future__ import annotations

import json
import os
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader

from orchestrator.outreach import slide_lines
from tools import files

FIXTURES = Path(__file__).parent.parent / "fixtures" / "agents"
ABOUT = {"company": "Kestrel AI Labs", "project_id": 7, "version": 2, "date": "21 Dec 2026"}
FIT = {"Hackathons": 82, "Projects": 74}


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text())


def read(pdf: bytes) -> tuple[int, str]:
    reader = PdfReader(BytesIO(pdf))
    return len(reader.pages), " ".join("\n".join(p.extract_text() for p in reader.pages).split())


def test_brief_has_all_sections_on_one_page__FR_BRF_01__FR_BRF_02():
    pages, text = read(files.brief_pdf(load("write_brief"), fit=FIT, **ABOUT))
    assert pages == 1
    for part in (
        "Company brief: Kestrel AI Labs",
        "21 Dec 2026",
        "Project 7",
        "Version 2",
        "Industry",
        "Industrial AI",
        "What they do",
        "How we align",
        "Hackathons (82% fit):",
        "Projects (74% fit):",
        "Key projects",
        "Suggested angle",
        "Sources",
        "kestrel.example.com/news",
    ):
        assert part in text, part
    assert "Shortened" not in text


@pytest.mark.parametrize("words", [60, 400, 3000])
def test_long_brief_still_fits_one_page__FR_BRF_01(words):
    long = " ".join(["collaboration"] * words)
    brief = {
        "industry": long,
        "what_they_do": long,
        "suggested_angle": long,
        "alignment": [{"portfolio": p, "how": long} for p in FIT] * 2,
        "key_projects": [long] * 12,
        "sources": [{"fact": long, "url": "https://x.example.com/" + "a" * 300}] * 20,
    }
    pages, text = read(files.brief_pdf(brief, fit=FIT, **ABOUT))
    assert pages == 1 and "Shortened to fit one page" in text
    assert "Suggested angle" in text


def test_brief_with_special_characters_and_gaps__FR_RES_01():
    brief = {
        "industry": "R&D <b>tools</b> & more",
        "what_they_do": "",
        "suggested_angle": "Naïve → 智能 “ok”",
        "alignment": [],
        "key_projects": [],
        "sources": [{"fact": "F", "url": "javascript:alert(1)"}],
    }
    raw = files.brief_pdf(brief, fit={}, **{**ABOUT, "company": 'A & B <"x">'})
    _, text = read(raw)
    assert "R&D <b>tools</b> & more" in text and "[not sure]" in text
    assert "Naïve ->" in text and "“ok”" in text
    assert "javascript" not in text and b"javascript" not in raw


def test_very_long_word_does_not_break_the_brief():
    brief = {"industry": "x" * 20000, "what_they_do": "y", "suggested_angle": "z"}
    assert read(files.brief_pdf(brief, fit={}, **ABOUT))[0] == 1


def test_meeting_notes_sections_and_every_slide__FR_PIT_06():
    deck = load("build_deck")
    heads = [slide_lines(sl)[0] for sl in deck["slides"]]
    _, text = read(files.meeting_notes_pdf(deck, heads, **ABOUT))
    assert "Made from deck version 2" in text and "Agenda (30 min)" in text
    assert "Introductions (5 min)" in text and "Lead with Hackathons." in text
    for sl in deck["slides"]:
        assert f"Slide {sl['number']}:" in text and sl["summary"] in text


def test_paths_one_folder_per_project__TR_15(tmp_path):
    p = files.brief_path(tmp_path, 7, "GetGo Technologies Pte. Ltd.", 2)
    assert p == tmp_path / "briefs" / "7" / "getgo-technologies-pte-ltd_brief_v2.pdf"
    assert (
        files.deck_path(tmp_path, 7, "A/../B", 1) == tmp_path / "decks" / "7" / "a-b_deck_v1.pptx"
    )
    assert files.notes_path(tmp_path, 7, "智能", 1).name == "company_meeting_notes_v1.pdf"


def test_saved_file_is_never_overwritten__TR_08(tmp_path):
    p = tmp_path / "briefs" / "1" / "a.pdf"
    files.save_once(p, lambda: b"one")
    files.save_once(p, lambda: b"two")
    assert p.read_bytes() == b"one"


def test_failed_save_leaves_nothing_behind(tmp_path, monkeypatch):
    def full(*a):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(files.os, "replace", full)
    with pytest.raises(OSError):
        files.save_once(tmp_path / "x" / "a.pdf", lambda: b"one")
    assert list((tmp_path / "x").iterdir()) == []


def test_delete_only_this_projects_files__FR_NAV_03(tmp_path):
    for pid in (1, 11):
        files.save_once(files.brief_path(tmp_path, pid, "A", 1), lambda: b"b")
        files.save_once(files.deck_path(tmp_path, pid, "A", 1), lambda: b"d")
    files.delete_project_files(tmp_path, 1)
    files.delete_project_files(tmp_path, 1)  # nothing left: no error
    left = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file())
    assert left == ["briefs/11/a_brief_v1.pdf", "decks/11/a_deck_v1.pptx"]


def test_file_from_an_earlier_database_is_not_reused__TR_08(tmp_path):
    """After a database reset, project 1 version 1 can exist twice: never send the old one."""
    p = files.save_once(tmp_path / "1" / "a_brief_v1.pdf", lambda: b"old company")
    os.utime(p, (1_700_000_000, 1_700_000_000))
    made_at = "2026-12-21T05:00:00+00:00"
    assert files.save_once(p, lambda: b"new", made_at).read_bytes() == b"new"
    assert (tmp_path / "1" / "a_brief_v1_old_1700000000.pdf").read_bytes() == b"old company"


def test_odd_minutes_do_not_break_the_notes__FR_PIT_06():
    deck = {"agenda": [{"item": "Hi", "minutes": "<b"}, {"item": "Ok", "minutes": 5}], "slides": []}
    _, text = read(files.meeting_notes_pdf(deck, [], **ABOUT))
    assert "Hi (<b min)" in text and "Agenda (5 min)" in text
