"""The six agent modules: input built from project data, Python checks that hold
whatever the prompt says (FR-FIND-01, 04, FR-RES-01, FR-MAT-01, 06, FR-BRF-01,
FR-EML-01, 02, FR-CON-03 to 06, FR-PIT-01, 02, FR-GML-09). Fake backend only."""

from __future__ import annotations

import copy
import inspect
import json
from pathlib import Path

import jsonschema
import pytest

from agents import contact_finder, deck_builder, writer
from agents.base import AgentError, AgentRunner, load_schema, load_tasks
from agents.samples import SampleAgents
from agents.team import ClaudeAgents
from tests.agents.test_base import FakeBackend, make_cfg

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "agents"


def fixture(task: str):
    path = FIXTURES / f"{task}.json"
    if path.exists():
        return json.loads(path.read_text())
    return (FIXTURES / f"{task}.txt").read_text().strip()


def team(*answers):
    usage: list[dict] = []
    backend = FakeBackend(*answers)
    return ClaudeAgents(AgentRunner(make_cfg(), backend, usage.append)), backend, usage


def payload(backend: FakeBackend, n: int = 0) -> dict:
    return json.loads(
        backend.prompts[n].split("Input (JSON):\n", 1)[1].split("\n\nYour previous")[0]
    )


@pytest.mark.parametrize("task", sorted(load_tasks()))
def test_fixture_for_each_task_fits_its_schema(task):
    spec = load_tasks()[task]
    name = {
        "revise_email": "write_outreach",
        "write_reminder": "write_outreach",
        "write_thank_you": "write_outreach",
        "write_answer": "write_outreach",
        "edit_deck": "build_deck",
    }.get(task, task)
    schema = load_schema(spec.schema_path)
    if schema is None:
        assert isinstance(fixture(name), str)
    else:
        jsonschema.validate(fixture(name), schema)


def test_claude_agents_offer_every_sample_method_with_the_same_arguments():
    for name, fn in inspect.getmembers(SampleAgents, inspect.iscoroutinefunction):
        real = getattr(ClaudeAgents, name)
        assert list(inspect.signature(real).parameters) == list(inspect.signature(fn).parameters), (
            name
        )


# --- Prospector ---


async def test_prospector_leaves_out_shown_companies__FR_FIND_04():
    agents, backend, usage = team(fixture("find_companies"))
    out = await agents.find_companies(
        1, "AI in Singapore", ["bluefin data", "Lumen Edge"], ["Grab"]
    )
    names = [c["name"] for c in out["companies"]]
    assert "Lumen Edge" not in names and "Bluefin Data Pte. Ltd." not in names
    assert payload(backend) == {
        "criteria": "AI in Singapore",
        "exclude": ["bluefin data", "Lumen Edge"],
        "previous_projects": ["Grab"],
    }
    assert usage[0]["stage"] == "find" and usage[0]["agent"] == "prospector"


async def test_prospector_asks_again_when_fewer_than_five_without_a_reason__FR_FIND_01():
    few = {"companies": fixture("find_companies")["companies"][:2], "note": ""}
    agents, backend, _ = team(few, fixture("find_companies"))
    out = await agents.find_companies(1, "x", [])
    assert len(out["companies"]) == 6 and len(backend.prompts) == 2


async def test_prospector_accepts_few_with_a_note():
    few = {"companies": fixture("find_companies")["companies"][:2], "note": "Niche criteria."}
    agents, _, _ = team(few)
    assert len((await agents.find_companies(1, "x", []))["companies"]) == 2


# --- Researcher ---


async def test_researcher_gets_website_and_criteria__FR_RES_01():
    agents, backend, _ = team(fixture("research_company"))
    out = await agents.research_company(3, "Kestrel AI", "https://k.example.com", "vision")
    assert payload(backend)["company"] == {"name": "Kestrel AI", "website": "https://k.example.com"}
    assert out["company"] == "Kestrel AI"  # the project's name is kept
    assert out["sources"]  # FR-RES-02


# --- Matcher ---


async def test_matcher_needs_all_four_portfolios__FR_MAT_01():
    twice = copy.deepcopy(fixture("match_portfolios"))
    twice["scores"][3]["portfolio"] = "Projects"
    agents, _, _ = team(twice, twice)
    with pytest.raises(AgentError):
        await agents.match_portfolios(1, {})


async def test_ranking_answer_is_at_most_four_sentences__FR_MAT_06():
    long = "One. Two! Three? Four. Five."
    agents, backend, _ = team(long)
    answer = await agents.ranking_question(1, "Why not Podcast?", fixture("match_portfolios"))
    assert answer == "One. Two! Three? Four."
    assert backend.calls[0][1] == "claude-haiku-5-5"


# --- Writer ---


async def test_brief_alignment_top_ranked_first__FR_BRF_01():
    brief = copy.deepcopy(fixture("write_brief"))
    brief["alignment"].reverse()
    agents, backend, _ = team(brief)
    out = await agents.write_brief(1, {}, fixture("match_portfolios"), ["Projects", "Hackathons"])
    assert [a["portfolio"] for a in out["alignment"]] == ["Hackathons", "Projects"]
    assert [p["portfolio"] for p in payload(backend)["selected_portfolios"]] == [
        "Hackathons",
        "Projects",
    ]


async def test_brief_must_cover_every_selected_portfolio():
    brief = copy.deepcopy(fixture("write_brief"))
    brief["alignment"] = brief["alignment"][:1]
    agents, backend, _ = team(brief, fixture("write_brief"))
    await agents.write_brief(1, {}, fixture("match_portfolios"), ["Projects", "Hackathons"])
    assert "alignment needs one item" in backend.prompts[1]


async def test_outreach_leads_with_top_portfolio_and_greets_by_name__FR_EML_01_02():
    no_top = {**fixture("write_outreach"), "body": "Hi Jamie,\n\nLet us talk.\n\nBest regards,"}
    agents, backend, _ = team(no_top, fixture("write_outreach"))
    out = await agents.write_outreach(
        1,
        {},
        {"x": 1, "_portfolios": ["a"]},
        ["Projects", "Hackathons"],
        "Jamie Tan",
        ["cc@example.com"],
        fixture("match_portfolios"),
    )
    first = payload(backend)
    assert first["to"] == {"name": "Jamie Tan"} and first["cc"] == ["cc@example.com"]
    assert "_portfolios" not in first["brief"]
    assert "top portfolio, Hackathons" in backend.prompts[1]
    assert out["body"].endswith("Best regards,")


@pytest.mark.parametrize(
    "body",
    [
        "Hi,\n\nText.\n\nBest regards,\nKeane\n[Role], MLDA @ NTU\n[Phone placeholder]",
        "Hi,\n\nText.\n\nBest regards,",
        "Hi,\n\nText.\n\nbest regards\nKeane",
    ],
)
def test_ai_sign_off_is_cut_at_the_closing_line__FR_GML_09(body):
    assert writer.end_at_closing(body).split("\n")[-1].lower().startswith("best regards")
    assert "Keane" not in writer.end_at_closing(body)


async def test_follow_ups_get_the_thread_and_end_at_closing():
    email = {**fixture("write_outreach"), "body": "Hi,\n\nThanks.\n\nBest regards,\nKeane"}
    agents, backend, usage = team(email, email, email)
    thread = [{"kind": "outreach", "subject": "S", "body": "B", "sent_at": "01 Dec 2026"}]
    r = await agents.write_reminder(1, "Acme", {"subject": "S", "body": "B"}, 2, thread)
    t = await agents.write_thank_you(1, "Acme", "after the meeting", thread)
    a = await agents.write_answer(1, "Acme", "What dates?", thread)
    assert payload(backend, 0)["reminder_number"] == 2 and payload(backend, 0)["thread"] == thread
    assert payload(backend, 1)["reason"] == "after the meeting"
    assert payload(backend, 2)["question"] == "What dates?"
    assert all(x["body"].endswith("Best regards,") for x in (r, t, a))
    assert {u["stage"] for u in usage} == {"follow_up"}


# --- Contact Finder ---


def test_contact_without_published_email_source_has_no_email__FR_CON_06():
    c = contact_finder.clean_contact(
        {
            "name": "A",
            "role": "r",
            "reason": "x",
            "source_url": "https://e.com/team",
            "linkedin_url": "https://www.linkedin.com/company/acme",
            "public_email": "a.b@e.com",
            "email_source_url": None,
        }
    )
    assert c["public_email"] is None and c["linkedin_url"] is None  # FR-CON-05 link rule


def test_contact_without_source_is_dropped__NFR_PRIV_01():
    assert contact_finder.clean_contact({"name": "A", "source_url": "", "role": "r"}) is None


async def test_contacts_redirect_and_skip_already_found__FR_CON_03_04():
    agents, backend, _ = team(fixture("find_contacts"))
    out = await agents.find_contacts(
        1, "Kestrel", "head of partnerships", {"a": 1}, ["Hackathons"], ["jamie tan"]
    )
    assert payload(backend)["direction"] == "head of partnerships"
    assert [c["name"] for c in out["contacts"]] == ["Wei Ling Ong"]
    assert all(c["source_url"] for c in out["contacts"])


# --- Deck Builder ---


async def test_deck_checks_order_and_agenda__FR_PIT_01():
    good = fixture("build_deck")
    assert deck_builder.deck_problems(good, 30) == []
    bad = copy.deepcopy(good)
    bad["slides"].reverse()
    bad["agenda"][0]["minutes"] = 50
    problems = deck_builder.deck_problems(bad, 30)
    assert any("in order" in p for p in problems)
    assert any("title slide" in p for p in problems)
    assert any("agenda minutes" in p for p in problems)


async def test_build_deck_passes_email_and_meeting_length():
    agents, backend, usage = team(fixture("build_deck"))
    out = await agents.build_deck(1, {}, {"_portfolios": []}, ["Hackathons"], {"subject": "S"})
    p = payload(backend)
    assert p["meeting_length_minutes"] == 30 and p["email_sent"] == {"subject": "S"}
    assert out["changed_slides"] == [s["number"] for s in out["slides"]]
    assert usage[0]["stage"] == "pitch"


async def test_edit_deck_must_keep_the_slides__FR_PIT_02():
    deck = fixture("build_deck")
    fewer = {**deck, "slides": deck["slides"][:-1]}
    agents, backend, _ = team(fewer, deck)
    await agents.edit_deck(1, {**deck, "_portfolios": ["x"]}, "Slide 2: shorter", [2])
    assert "_portfolios" not in payload(backend)["previous"]
    assert "keep the same slides" in backend.prompts[1]


async def test_top_portfolio_matched_by_its_key_word():
    scores = copy.deepcopy(fixture("match_portfolios"))
    for s in scores["scores"]:
        s["score"] = 90 if s["portfolio"] == "Learning workshops" else 10
    email = {**fixture("write_outreach"), "body": "Hi,\n\nWe run workshops.\n\nBest regards,"}
    agents, backend, _ = team(email)
    await agents.write_outreach(1, {}, {}, ["Learning workshops"], None, [], scores)
    assert len(backend.prompts) == 1  # "workshops" is enough


async def test_email_without_closing_line_is_asked_again__FR_GML_09():
    no_close = {**fixture("write_outreach"), "body": "Hi,\n\nHackathons idea.\n\nKeane\nMLDA"}
    agents, backend, _ = team(no_close, fixture("write_outreach"))
    await agents.revise_email(1, {"subject": "S", "body": "B"}, "shorter")
    assert writer.NEED_CLOSING in backend.prompts[1]
