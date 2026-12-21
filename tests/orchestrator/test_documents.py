"""Documents on an existing project: everything saved, latest first, older on request
(FR-MENU-07). Read-only: viewing never moves the project or calls an agent."""

from __future__ import annotations

from orchestrator.documents import NO_DOCUMENTS
from tools import data


async def test_no_documents_no_button__FR_MENU_07(bot):
    p = await bot.new_project()
    await bot.press_data("open", p.id)
    assert "Documents" not in bot.labels()
    await bot.press_data("docs", p.id)
    assert bot.text == NO_DOCUMENTS


async def test_lists_everything_saved__FR_MENU_07(bot):
    p = await bot.to_sent()
    await bot.press("Now")
    await bot.press_data("open", p.id)
    await bot.press("Documents")
    assert bot.labels() == [
        "Company profile",
        "Portfolio ranking",
        "Brief",
        "Brief PDF",
        "Outreach email",
        "Pitch deck, agenda and talking points",
        "Pitch deck (.pptx)",
        "Meeting notes PDF",
        "Back to project",
    ]


async def test_view_is_read_only__FR_MENU_07(bot, agents):
    p = await bot.to_sent()
    await bot.press("Now")
    stage, calls = bot.project(p.id).stage, list(agents.calls)
    await bot.press_data("docs", p.id)
    for label in ("Company profile", "Portfolio ranking", "Brief", "Pitch deck"):
        await bot.press(label)
        assert "Approve" not in bot.labels() and "Continue" not in bot.labels()
        await bot.press("Back to documents")
    assert bot.project(p.id).stage == stage and agents.calls == calls


async def test_sent_email_shows_who_and_when__FR_MENU_07__FR_ACC_03(bot):
    p = await bot.to_sent()
    await bot.press_data("doc", p.id, "outreach")
    assert "Outreach email (version 1): sent by Keane on" in bot.text
    assert "To: jane@acme.com" in bot.text and "Subject:" in bot.text


async def test_latest_then_older_versions__FR_MENU_07(bot):
    p = await bot.to_email_draft()
    await bot.press("Refine")
    await bot.type("shorter")
    await bot.press_data("docs", p.id)
    assert "Outreach email (2 versions)" in bot.labels()
    await bot.press("Outreach email (2 versions)")
    assert "version 2): draft, not sent" in bot.text
    await bot.press("Older versions")
    assert bot.labels()[0].startswith("Version 2 (draft") and bot.labels()[1].startswith(
        "Version 1 (draft"
    )
    await bot.press("Version 1")
    assert "(Older version 1 of 2)" in bot.text
    assert "Sample revision" not in bot.text


async def test_search_rounds_and_cancelled_project__FR_MENU_07(bot):
    p = await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    await bot.press("Search again")
    await bot.press("Same criteria")
    await bot.command("cancel")
    await bot.press_data("open", p.id)
    await bot.press("Documents")
    await bot.press("Search results (2 rounds)")
    assert "Search round 2: AI" in bot.text
    await bot.press("Older versions")
    await bot.press("Version 1")
    assert "Search round 1: AI" in bot.text
    assert bot.project(p.id).stage == "cancelled"


async def test_unknown_document_is_stale(bot):
    p = await bot.new_project()
    await bot.press_data("doc", p.id, "secrets")
    assert "no longer works" in bot.text
    assert data.get_project(bot.conn, p.id).stage == "draft"
