"""FR-KB-02: the source file of each club fact is saved with every draft and shown to
Keane, but never sent."""

import pytest

from orchestrator.outreach import merged_sources
from tools import data

FACT = [{"fact": "900+ participants", "file": "profile.md"}]


@pytest.fixture
def sourced(agents, monkeypatch):
    """Every draft comes back citing one club file."""
    given = []

    def add(name):
        real = getattr(type(agents), name)

        async def wrapper(*args, **kwargs):
            given.append((name, args))
            return {**await real(agents, *args, **kwargs), "club_sources": FACT}

        monkeypatch.setitem(agents.__dict__, name, wrapper)

    for name in ("write_brief", "write_outreach", "revise_email", "write_answer", "build_deck"):
        add(name)
    return given


async def test_email_draft_keeps_and_shows_its_sources(bot, mail, sourced):
    p = await bot.to_email_draft()
    assert "Club facts used (not in the email):\n  - 900+ participants [profile.md]" in bot.text
    assert data.latest_email(bot.conn, p.id, "outreach").based_on["club_sources"] == FACT
    await bot.press("Refine")
    await bot.type("shorter")
    name, args = sourced[-1]
    assert name == "revise_email" and args[1]["club_sources"] == FACT
    assert data.latest_email(bot.conn, p.id, "outreach").based_on["club_sources"] == FACT
    await bot.press("Approve & Send")
    assert "profile.md" not in mail.sent[0].body and "Club facts" not in mail.sent[0].body


async def test_same_draft_is_reused_after_sources_are_saved(bot, sourced):
    await bot.to_email_draft()
    await bot.press("Edit To / CC")
    await bot.press("Continue")
    assert [n for n, _ in sourced].count("write_outreach") == 1


async def test_drafts_without_club_facts_show_no_list(bot):
    await bot.to_email_draft()
    assert "Club facts used" not in bot.text


async def test_brief_deck_and_answer_show_their_sources(bot, sourced):
    p = await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    assert "900+ participants [profile.md]" in bot.text  # the brief
    assert data.latest_output(bot.conn, p.id, "brief").content["club_sources"] == FACT
    await bot.press("Understand")
    await bot.press("Change To")
    await bot.type("jane@acme.com")
    await bot.press("Continue")
    await bot.press("Approve & Send")
    await bot.press("Now")
    assert "900+ participants [profile.md]" in bot.text  # the deck
    await bot.press_data("open", p.id)
    await bot.press("Send follow-up")
    await bot.press("Answer a query")
    await bot.type("How many came?")
    assert "900+ participants [profile.md]" in bot.text
    assert data.latest_email(bot.conn, p.id, "answer").based_on["club_sources"] == FACT


def test_deck_edit_keeps_the_sources_of_other_slides():
    new = {"fact": "12 episodes", "file": "deck.pptx"}
    assert merged_sources({"club_sources": FACT}, {"club_sources": [*FACT, new]}) == [*FACT, new]
    assert merged_sources({"club_sources": FACT}, {}) == FACT
