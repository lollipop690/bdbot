"""Files in the flow: sent at stages 4 and 6, on request, and under Documents."""

from __future__ import annotations

import pytest
from pptx import Presentation

from orchestrator import filing
from tools import data, deck, files


def docs(bot):
    return [scr.document for scr in bot.screens if scr.document]


async def to_brief(bot, company="Acme Robotics"):
    p = await bot.to_research(company)
    await bot.press("Continue")
    await bot.press("Approve")
    return p


async def to_deck(bot):
    p = await bot.to_sent()
    await bot.press("Now")
    return p


async def test_brief_pdf_is_saved_and_sent__FR_BRF_02__TR_15(bot, data_dir):
    p = await to_brief(bot)
    path = data_dir / "briefs" / str(p.id) / "acme-robotics_brief_v1.pdf"
    assert docs(bot) == [path] and path.read_bytes().startswith(b"%PDF")
    assert bot.screens[-1].document is None and "Understand" in bot.labels()


async def test_brief_save_fails_the_bot_says_so__FR_BRF_02(bot, monkeypatch):
    def full(*a):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(files, "save_once", full)
    p = await to_brief(bot)
    assert docs(bot) == []
    assert "Brief PDF (version 1) could not be made" in bot.text
    assert "No space left on device" in bot.text
    assert bot.project(p.id).stage == "brief"
    await bot.press("Understand")  # the project goes on
    assert "Recipients" in bot.text


async def test_new_portfolios_make_a_second_pdf__FR_NAV_03(bot, data_dir):
    p = await to_brief(bot)
    first = docs(bot)[0]
    before = first.read_bytes()
    await bot.command("back")
    await bot.press("3 Match")
    await bot.press("Edit")
    selected = bot.project(p.id).portfolios
    other = next(x for x in ("Podcast", "Projects", "Hackathons") if x not in selected)
    b = next(b for scr in bot.screens for r in scr.buttons for b in r if other in b.label)
    await bot.press_data(b.action, *b.args)
    await bot.press("Done")
    await bot.press("Approve")
    assert docs(bot)[0].name == "acme-robotics_brief_v2.pdf"
    assert first.read_bytes() == before


async def test_new_company_deletes_old_files_only__FR_NAV_03(bot, data_dir):
    other = await to_brief(bot, "Zeta Bank")
    p = await to_brief(bot, "Acme Robotics")
    await bot.command("back")
    await bot.press("1 Find")
    await bot.press("I have a company")
    await bot.type("Kestrel AI")
    assert not (data_dir / "briefs" / str(p.id)).exists()
    assert (data_dir / "briefs" / str(other.id) / "zeta-bank_brief_v1.pdf").is_file()


async def test_files_that_cannot_be_deleted_are_named__FR_NAV_03(bot, monkeypatch):
    p = await to_brief(bot)

    def denied(*a):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(files, "delete_project_files", denied)
    await bot.command("back")
    await bot.press("1 Find")
    await bot.press("I have a company")
    await bot.type("Kestrel AI")
    assert f"Delete them by hand in data/briefs/{p.id}/" in bot.text


async def test_deck_is_built_saved_and_sent__FR_PIT_03__TR_15(bot, data_dir):
    p = await to_deck(bot)
    path = data_dir / "decks" / str(p.id) / "acme-robotics_deck_v1.pptx"
    assert docs(bot) == [path]
    saved = data.latest_output(bot.conn, p.id, "deck").content
    assert len(Presentation(str(path)).slides) == len(saved["slides"])
    assert bot.labels() == [
        "Approve",
        "Edit",
        "Download deck (.pptx)",
        "Meeting notes PDF",
        "Cancel",
    ]


async def test_download_sends_the_same_file_with_the_buttons__FR_PIT_03(bot, agents):
    await to_deck(bot)
    path, calls = docs(bot)[0], list(agents.calls)
    stamp = path.stat().st_mtime_ns
    await bot.press("Download deck")
    assert docs(bot) == [path] and path.stat().st_mtime_ns == stamp
    assert agents.calls == calls
    await bot.press("Approve")  # the buttons came back with the file
    assert "Deck version 1 saved" in bot.text


async def test_meeting_notes_button__FR_PIT_06(bot, data_dir):
    p = await to_deck(bot)
    await bot.press("Meeting notes PDF")
    path = data_dir / "decks" / str(p.id) / "acme-robotics_meeting_notes_v1.pdf"
    assert docs(bot) == [path] and path.is_file() and "Approve" in bot.labels()


async def test_meeting_notes_fail_the_bot_says_so__FR_PIT_06(bot, monkeypatch):
    await to_deck(bot)

    def broken(*a, **k):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(files, "meeting_notes_pdf", broken)
    await bot.press("Meeting notes PDF")
    assert "Meeting notes PDF (version 1) could not be made" in bot.text
    assert "secret detail" not in bot.text and "Approve" in bot.labels()


@pytest.mark.parametrize(
    "err", [ImportError("pptx"), deck.DeckError("the club template is missing")]
)
async def test_no_pptx_gives_an_outline_file__FR_PIT_03(bot, monkeypatch, err):
    def broken(*a, **k):
        raise err

    monkeypatch.setattr(deck, "build_deck", broken)
    await to_deck(bot)
    await bot.press("Download deck")
    path = docs(bot)[0]
    assert path.name == "acme-robotics_deck_v1_outline.txt"
    text = path.read_text()
    assert "Slide 1:" in text and "Agenda:" in text
    assert "Here is a text outline instead" in bot.text and "Approve" in bot.labels()


async def test_edit_makes_a_new_file_and_keeps_the_old__FR_PIT_02(bot):
    await to_deck(bot)
    first = docs(bot)[0]
    before = first.read_bytes()
    await bot.press("Edit")
    await bot.type("Slide 3: add dates")
    second = docs(bot)[0]
    assert second.name == "acme-robotics_deck_v2.pptx" and first.read_bytes() == before

    def texts(path):
        return [
            [s.text_frame.text for s in sl.shapes if s.has_text_frame]
            for sl in Presentation(str(path)).slides
        ]

    old, new = texts(first), texts(second)
    assert [i for i, (a, b) in enumerate(zip(old, new, strict=True), start=1) if a != b] in (
        [3],
        [],
    )
    assert old[:2] + old[3:] == new[:2] + new[3:]


async def test_documents_has_the_files_and_older_versions__FR_MENU_07(bot, agents):
    p = await to_deck(bot)
    await bot.press("Edit")
    await bot.type("Slide 3: add dates")
    stage, calls = bot.project(p.id).stage, list(agents.calls)
    await bot.press_data("docs", p.id)
    assert "Brief PDF" in bot.labels() and "Meeting notes PDF (2 versions)" in bot.labels()
    await bot.press("Pitch deck (.pptx) (2 versions)")
    assert docs(bot)[0].name.endswith("_deck_v2.pptx")
    await bot.press("Older versions")
    await bot.press("Version 1")
    assert docs(bot)[0].name.endswith("_deck_v1.pptx") and "(Older version 1 of 2)" in bot.text
    await bot.press("Back to documents")
    await bot.press("Brief PDF")
    assert docs(bot)[0].name.endswith("_brief_v1.pdf")
    assert bot.project(p.id).stage == stage and agents.calls == calls


async def test_project_from_before_stage_7_gets_its_files__FR_MENU_07(bot, data_dir):
    p = await to_deck(bot)
    files.delete_project_files(data_dir, p.id)
    await bot.press_data("doc", p.id, filing.BRIEF_PDF)
    assert docs(bot)[0].is_file()
