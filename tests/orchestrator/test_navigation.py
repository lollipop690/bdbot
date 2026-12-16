"""Back, Cancel, Reopen, Existing project and Resume.

FR-NAV-01 to 05, FR-MENU-04, FR-MENU-05.
"""

from __future__ import annotations

from orchestrator.projects import BACK_TO_FIND_NOTE, LOCKED, NO_BACK
from orchestrator.screens import NO_OPEN
from tools import data


async def _at_brief(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    return bot.project()


async def test_back_offers_earlier_stages__FR_NAV_01(bot):
    await _at_brief(bot)
    await bot.press("Back")
    assert bot.labels() == ["1 Find", "2 Research", "3 Match"]
    await bot.command("back")
    assert bot.labels() == ["1 Find", "2 Research", "3 Match"]


async def test_back_reuses_saved_ranking__FR_NAV_02(bot, agents):
    p = await _at_brief(bot)
    await bot.press("Back")
    calls = list(agents.calls)
    await bot.press("3 Match")
    assert bot.project().stage == "match"
    assert "Stage 3: Match" in bot.text
    assert agents.calls == calls  # no new AI call
    await bot.press("Approve")  # same portfolios: same brief
    assert data.latest_output(bot.conn, p.id, "brief").version == 1
    assert agents.calls == calls


async def test_new_portfolios_make_new_versions__FR_NAV_03(bot):
    p = await _at_brief(bot)
    await bot.press("Understand")
    await bot.press("Change To")
    await bot.type("jane@acme.com")
    await bot.press("Continue")
    await bot.press("Back")
    await bot.press("3 Match")
    await bot.press("Edit")
    await bot.press("▫️")  # add another portfolio
    await bot.press("Done")
    await bot.press("Approve")
    briefs = data.output_versions(bot.conn, p.id, "brief")
    assert [b.version for b in briefs] == [1, 2]  # v1 kept
    assert briefs[1].content["_portfolios"] == bot.project().portfolios
    await bot.press("Understand")
    assert "Email draft (version 2)" in bot.text  # new draft from brief v2
    assert data.get_email(bot.conn, 1).status == "draft"  # v1 kept


async def test_back_to_find_and_same_company_keeps_work__FR_NAV_02(bot, agents):
    p = await _at_brief(bot)
    await bot.press("Back")
    await bot.press("1 Find")
    assert BACK_TO_FIND_NOTE in bot.text
    assert bot.project().stage == "find"
    await bot.press("I have a company")
    calls = list(agents.calls)
    await bot.type("Acme Robotics")
    assert bot.project().stage == "research"
    assert agents.calls == calls
    assert data.latest_output(bot.conn, p.id, "ranking") is not None


async def test_new_company_deletes_later_outputs__FR_NAV_03(bot):
    p = await _at_brief(bot)
    await bot.press("Understand")
    await bot.press("Change To")
    await bot.type("jane@acme.com")
    await bot.press("Back")
    await bot.press("1 Find")
    await bot.press("I have a company")
    await bot.type("Beta Labs")
    assert "New company: the saved work for Acme Robotics was deleted." in bot.text
    q = bot.project()
    assert (q.company, q.to, q.portfolios) == ("Beta Labs", [], [])
    for kind in ("ranking", "brief"):
        assert data.latest_output(bot.conn, p.id, kind) is None
    assert data.latest_output(bot.conn, p.id, "profile").content["company"] == "Beta Labs"


async def test_back_locked_after_send__FR_NAV_01(bot):
    await bot.to_sent()
    await bot.command("back")
    assert bot.text == LOCKED


async def test_back_not_on_stage_1(bot):
    await bot.new_project()
    await bot.command("back")
    assert bot.text == NO_BACK


async def test_commands_with_no_open_project(bot):
    for name in ("back", "cancel"):
        await bot.command(name)
        assert bot.text == NO_OPEN


async def test_cancel_and_reopen_with_saved_ranking__FR_NAV_04__FR_NAV_05(bot, agents):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Cancel")
    p = bot.project()
    assert (p.stage, p.cancelled_at_stage) == ("cancelled", "match")
    assert "cancelled at stage 3 Match" in bot.text
    calls = list(agents.calls)
    await bot.press("Reopen")
    assert bot.project().stage == "match"
    assert "Stage 3: Match" in bot.text and "Reopened" in bot.text
    assert agents.calls == calls


async def test_cancel_command_and_duplicate_check_still_counts__FR_NAV_04(bot):
    await bot.to_research("GXS Bank")
    await bot.command("cancel")
    assert bot.project().stage == "cancelled"
    await bot.new_project("Second")
    await bot.press("I have a company")
    await bot.type("GXS Bank")
    assert "Proceed anyway" in bot.labels()


async def test_cancel_at_every_stage__FR_NAV_04(bot):
    await bot.new_project()
    assert "Cancel" in bot.labels()  # stage 0
    await bot.press("Find a company")
    await bot.type("AI")
    assert "Cancel" in bot.labels()  # stage 1
    await bot.press("Select 1.")
    assert "Cancel" in bot.labels()  # stage 2
    await bot.press("Continue")
    assert "Cancel" in bot.labels()  # stage 3
    await bot.press("Approve")
    assert "Cancel" in bot.labels()  # stage 4
    await bot.press("Understand")
    assert "Cancel" in bot.labels()  # stage 5
    await bot.press("Change To")
    await bot.type("jane@acme.com")
    await bot.press("Continue")
    await bot.press("Approve & Send")
    await bot.press("Now")
    assert "Cancel" in bot.labels()  # stage 6


async def test_existing_lists_up_to_8_with_fields__FR_MENU_04(bot, conn):
    for i in range(10):
        data.create_project(conn, f"P{i}", 111, "Keane")
    await bot.press_data("menu", "existing")
    opens = [lb for lb in bot.labels()]
    assert len(opens) == 8 and opens[0] == "1. P9"
    for field in ("Company:", "Stage:", "Thread:", "Status:", "Owner: Keane"):
        assert field in bot.text


async def test_open_offers_resume_and_follow_up__FR_MENU_05(bot):
    p = await bot.to_sent()
    await bot.press_data("open", p.id)
    assert bot.labels() == ["Resume", "Send follow-up", "Documents"]
    assert "Last email sent by Keane on" in bot.text


async def test_resume_at_stage_4_with_saved_brief__FR_MENU_05(bot, agents):
    p = await _at_brief(bot)
    await bot.press_data("menu", "start")
    calls = list(agents.calls)
    await bot.press_data("menu", "existing")
    await bot.press("1. P")
    assert bot.labels() == ["Resume", "Documents"]
    await bot.press("Resume")
    assert "Stage 4: Brief (version 1)" in bot.text
    assert agents.calls == calls
    assert bot.project(p.id).stage == "brief"


async def test_open_cancelled_offers_reopen__FR_MENU_05(bot):
    p = await bot.to_research()
    await bot.command("cancel")
    await bot.press_data("open", p.id)
    assert bot.labels() == ["Reopen", "Documents"]
    assert "Stage: Cancelled (at 2 Research)" in bot.text


async def test_duplicate_flag_shown_on_project__FR_DUP_03(bot, conn):
    old = data.create_project(conn, "GXS 2025", 222, "Sam")
    data.set_company(conn, old.id, "GXS Bank")
    p = await bot.new_project("New one")
    await bot.press("I have a company")
    await bot.type("GXS Bank")
    await bot.press("Proceed anyway")
    await bot.press_data("open", p.id)
    assert 'Duplicate: yes, linked to "GXS 2025"' in bot.text
