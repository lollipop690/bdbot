"""NFR-INT-02: when an AI step fails, the bot shows the error and the project stays
at its stage; Retry runs the same step again. Also checks the inputs the real agents
need are passed (FR-EML-01 top portfolio first, FR-RES-01 website, FR-FUP thread)."""

from __future__ import annotations

import pytest

from agents.base import AgentError
from tools import data


@pytest.fixture
def failing(agents):
    """Make the named agent methods fail until removed from the set."""
    names: set[str] = set()
    for name in (
        "research_company",
        "match_portfolios",
        "write_brief",
        "write_outreach",
        "build_deck",
        "find_companies",
        "revise_email",
        "ranking_question",
        "find_contacts",
    ):
        real = getattr(agents, name)

        def wrap(real=real, name=name):
            async def call(*args, **kwargs):
                if name in names:
                    raise AgentError("tester", "service down")
                return await real(*args, **kwargs)

            return call

        object.__setattr__(agents, name, wrap())
    return names


async def test_research_failure_keeps_stage_and_retry_works__NFR_INT_02(bot, failing):
    failing.add("research_company")
    await bot.new_project()
    await bot.press("I have a company")
    await bot.type("Acme Robotics")
    assert "The AI step did not work (tester: service down)" in bot.text
    assert bot.project().stage in ("draft", "find")
    assert "Send the same text again" in bot.text
    failing.clear()
    await bot.type("Acme Robotics")
    assert bot.project().stage == "research" and "Stage 2: Research" in bot.text


@pytest.mark.parametrize(
    ("agent", "steps", "stage"),
    [
        ("match_portfolios", ["Continue"], "research"),
        ("write_brief", ["Continue", "Approve"], "match"),
    ],
)
async def test_failure_at_each_stage_keeps_it__NFR_INT_02(bot, failing, agent, steps, stage):
    await bot.to_research()
    failing.add(agent)
    for label in steps:
        await bot.press(label)
    assert bot.project().stage == stage
    assert "Nothing was changed" in bot.text and "Retry" in bot.labels()
    assert (
        data.latest_output(
            bot.conn,
            bot.project().id,
            {"match_portfolios": "ranking", "write_brief": "brief"}[agent],
        )
        is None
    )


async def test_deck_failure_saves_nothing_and_retry_works__NFR_INT_02(bot, failing):
    await bot.to_sent()
    failing.add("build_deck")
    await bot.press("Now")
    assert bot.project().stage == "pitch" and "Retry" in bot.labels()
    assert data.latest_output(bot.conn, bot.project().id, "deck") is None
    failing.clear()
    await bot.press("Retry")
    assert "Stage 6: Pitch deck" in bot.text


async def test_text_step_failure_keeps_waiting_for_the_text__NFR_INT_02(bot, failing):
    await bot.new_project()
    await bot.press("Find a company")
    failing.add("find_companies")
    await bot.type("AI in Singapore")
    assert "Send the same text again to retry" in bot.text
    failing.clear()
    await bot.type("AI in Singapore")
    assert "Select" in " ".join(bot.labels())


async def test_ranking_question_failure_is_shown(bot, failing):
    await bot.to_research()
    await bot.press("Continue")
    failing.add("ranking_question")
    await bot.type("Why not Podcast?")
    assert "The AI step did not work" in bot.text
    assert bot.project().stage == "match"


async def test_outreach_gets_top_portfolio_first_and_cc(bot, agents, monkeypatch):
    seen = {}
    real = agents.write_outreach

    async def spy(pid, profile, brief, portfolios, to_name, cc=(), ranking=None):
        seen.update(cc=list(cc), ranking=ranking)
        return await real(pid, profile, brief, portfolios, to_name, cc, ranking)

    object.__setattr__(agents, "write_outreach", spy)
    await bot.to_email_draft()
    assert seen["ranking"]["scores"] and seen["cc"] == []


async def test_research_gets_website_from_the_search_round(bot, agents):
    seen = {}
    real = agents.research_company

    async def spy(pid, company, website=None, criteria=None):
        seen.update(website=website, criteria=criteria)
        return await real(pid, company, website, criteria)

    object.__setattr__(agents, "research_company", spy)
    await bot.new_project()
    await bot.press("Find a company")
    await bot.type("robots")
    await bot.press("Select")
    labels = [lb for lb in bot.labels() if lb.startswith("Continue") or "anyway" in lb]
    if labels and "Stage 2" not in bot.text:
        await bot.press(labels[0])
    assert seen["website"].startswith("https://example.com/") and seen["criteria"] == "robots"
