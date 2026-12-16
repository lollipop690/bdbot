"""Stages 0-1: Find a company / I have a company, search rounds and the duplicate check.

FR-MENU-03, FR-FIND-01 to 05, FR-DUP-01 to 03.
"""

from __future__ import annotations

from orchestrator.company import ASK_COMPANY, ASK_CRITERIA, COMPANY_TOO_LONG
from orchestrator.screens import CLOSED
from tools import data

from .conftest import Driver


async def test_find_shows_5_to_10_with_select__FR_FIND_01(bot):
    await bot.new_project()
    await bot.press("Find a company")
    assert bot.text == ASK_CRITERIA
    await bot.type("AI infrastructure in Singapore")
    selects = [label for label in bot.labels() if label.startswith("Select")]
    assert 5 <= len(selects) <= 10
    assert "Round 1: AI infrastructure in Singapore" in bot.text
    assert "Why:" in bot.text
    assert bot.project().stage == "find"


async def test_have_one_asks_for_name__FR_MENU_03(bot):
    await bot.new_project()
    await bot.press("I have a company")
    assert bot.text == ASK_COMPANY
    await bot.type("Acme Robotics")
    p = bot.project()
    assert (p.company, p.stage) == ("Acme Robotics", "research")
    assert "Stage 2: Research" in bot.text


async def test_search_again_leaves_out_shown__FR_FIND_03__FR_FIND_04(bot):
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    first = data.latest_output(bot.conn, bot.project().id, "search_round").content["companies"]
    await bot.press("Search again")
    assert bot.labels() == ["Same criteria", "New criteria"]
    await bot.press("Same criteria")
    second = data.latest_output(bot.conn, bot.project().id, "search_round").content
    assert second["round"] == 2 and second["criteria"] == "AI"
    names1 = {c["name"] for c in first}
    assert names1.isdisjoint({c["name"] for c in second["companies"]})
    assert len(second["companies"]) >= 5


async def test_new_criteria(bot):
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    await bot.press("Search again")
    await bot.press("New criteria")
    assert bot.text == ASK_CRITERIA
    await bot.type("fintech")
    assert "Round 2: fintech" in bot.text


async def test_no_round_limit__FR_FIND_05(bot):
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    for _ in range(8):
        await bot.press("Search again")
        await bot.press("Same criteria")
    assert "Round 9" in bot.text
    assert "Search again" in bot.labels()
    assert len([lb for lb in bot.labels() if lb.startswith("Select")]) >= 5


async def test_results_mark_earlier_projects__FR_FIND_02(bot, conn):
    other = data.create_project(conn, "DC Outreach", 222, "Sam")
    data.set_company(conn, other.id, "Northwind Robotics")
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    assert "Northwind Robotics" in bot.text
    assert '⚠ Already in earlier projects:\n  - "DC Outreach" (owner: Sam' in bot.text


async def test_duplicate_on_typed_name__FR_DUP_01(bot, conn):
    old = data.create_project(conn, "GXS 2025", 222, "Sam")
    data.set_company(conn, old.id, "GXS Bank")
    data.cancel_project(conn, old.id)  # cancelled projects count too
    await bot.new_project("New one")
    await bot.press("I have a company")
    await bot.type("GXS Bank Pte. Ltd.")
    assert '"GXS 2025" (owner: Sam, stage: Cancelled, status: none)' in bot.text
    assert bot.labels() == ["Proceed anyway", "Choose another"]
    assert bot.project().company is None  # nothing linked yet


async def test_proceed_anyway_flags_and_links__FR_DUP_02__FR_DUP_03(bot, conn):
    old = data.create_project(conn, "GXS 2025", 222, "Sam")
    data.set_company(conn, old.id, "GXS Bank")
    await bot.new_project("New one")
    await bot.press("I have a company")
    await bot.type("GXS Bank")
    await bot.press("Proceed anyway")
    p = bot.project()
    assert p.is_duplicate and p.company == "GXS Bank" and p.stage == "research"
    assert [x.name for x in data.linked_projects(conn, p.id)] == ["GXS 2025"]
    assert 'Marked as a duplicate, linked to "GXS 2025".' in bot.text


async def test_choose_another_back_to_name_entry__FR_DUP_02(bot, conn):
    old = data.create_project(conn, "GXS 2025", 222, "Sam")
    data.set_company(conn, old.id, "GXS Bank")
    await bot.new_project("New one")
    await bot.press("I have a company")
    await bot.type("GXS Bank")
    await bot.press("Choose another")
    assert bot.text == ASK_COMPANY
    await bot.type("Other Co")
    assert bot.project().company == "Other Co" and not bot.project().is_duplicate


async def test_duplicate_on_select_and_choose_another_back_to_list__FR_DUP_01__FR_DUP_02(bot, conn):
    other = data.create_project(conn, "DC Outreach", 222, "Sam")
    data.set_company(conn, other.id, "Northwind Robotics")
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    await bot.press("Select 1. Northwind Robotics")
    assert "Northwind Robotics is already in earlier projects" in bot.text
    await bot.press("Choose another")
    assert "Round 1: AI" in bot.text  # the same list again
    await bot.press("Select 2.")
    assert bot.project().stage == "research"


async def test_old_select_button_after_moving_on_is_closed(bot):
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("AI")
    old = bot.find("Select 1.")
    await bot.press("Select 1.")
    await bot.press_data(old.action, *old.args)
    assert bot.text == CLOSED


async def test_long_company_name_asks_again(bot):
    await bot.new_project()
    await bot.press("I have a company")
    await bot.type("x" * 101)
    assert bot.text == COMPANY_TOO_LONG
    await bot.type("Short Co")
    assert bot.project().company == "Short Co"


async def test_waiting_for_criteria_survives_restart(conn, cfg, agents, mail, tmp_path):
    from storage.db import connect

    path = tmp_path / "restart.db"
    c1 = connect(path)
    d1 = Driver(c1, cfg, agents, mail)
    await d1.new_project()
    await d1.press("Find a company")
    c1.close()
    c2 = connect(path)
    d2 = Driver(c2, cfg, agents, mail)
    await d2.type("robots")
    assert "Round 1: robots" in d2.text
    c2.close()
