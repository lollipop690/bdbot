"""The runner with the club files: descriptions, the search tool and source checks
(FR-KB-01 to 04, TR-09). Fake backend and fake knowledge only."""

import json

import pytest

from agents.base import (
    AgentError,
    AgentRunner,
    ClaudeSdkBackend,
    club_server,
    load_tasks,
    search_answer,
    source_problems,
)
from tests.agents.test_base import GOOD_SCORES, FakeBackend, make_cfg

HITS = [{"text": "900+ participants", "file": "profile.md", "portfolio": "Hackathons"}]
EMAIL = {
    "subject": "S",
    "body": "Hello\n\nBest regards,",
    "greeting_name": "",
    "club_sources": [],
    "placeholders": [],
    "note": "",
}


class FakeKnowledge:
    def __init__(self, ready=True):
        self.is_ready = ready

    async def ready(self):
        return self.is_ready

    async def files(self):
        return {"profile.md"}

    async def portfolio_descriptions(self):
        return [{"portfolio": "Projects", "description": "[to add]", "file": None}]

    async def search_club_knowledge(self, query, portfolio=None):
        return HITS


class SearchBackend(FakeBackend):
    def __init__(self, *answers):
        super().__init__(*answers)
        self.searches = []

    async def call(self, task, prompt, model, schema, search=None):
        self.searches.append(search)
        return await super().call(task, prompt, model, schema)


def runner(*answers, knowledge):
    return AgentRunner(make_cfg(), SearchBackend(*answers), lambda _: None, knowledge=knowledge)


def email(*files):
    return {**EMAIL, "club_sources": [{"fact": "f", "file": f} for f in files]}


def test_agents_json_says_which_tasks_may_search():
    tasks = load_tasks()
    assert tasks["match_portfolios"].knowledge and tasks["build_deck"].knowledge
    assert not tasks["find_companies"].knowledge


def test_the_tool_may_also_be_listed_on_the_task(tmp_path):
    spec = {"skill": "writer", "model": "main", "tools": ["WebSearch", "search_club_knowledge"]}
    (tmp_path / "agents.json").write_text(json.dumps({"tasks": {"t": spec}}))
    task = load_tasks(tmp_path)["t"]
    assert task.knowledge and task.tools == ("WebSearch",)


async def test_descriptions_and_search_are_given__FR_KB_01_FR_KB_02():
    r = runner(GOOD_SCORES, knowledge=FakeKnowledge())
    await r.run("match_portfolios", {"profile": {}}, project_id=1, stage="match")
    assert '"portfolio_descriptions"' in r.backend.prompts[0]
    assert await r.backend.searches[0]("q", None) == HITS


async def test_no_index_means_to_add_and_no_tool__FR_KB_04():
    r = runner(GOOD_SCORES, knowledge=FakeKnowledge(ready=False))
    assert await r.run("match_portfolios", {}, project_id=1, stage="match") == GOOD_SCORES
    assert "[to add]" in r.backend.prompts[0] and r.backend.searches == [None]


async def test_other_tasks_get_neither():
    r = runner("Because.", knowledge=FakeKnowledge())
    await r.run("ranking_question", {}, project_id=1, stage="match")
    assert "portfolio_descriptions" not in r.backend.prompts[0] and r.backend.searches == [None]


async def test_invented_source_file_is_sent_back__FR_KB_03():
    good = email("CLAUDE.md", "profile.md")
    r = runner(email("made-up.pdf"), good, knowledge=FakeKnowledge())
    assert await r.run("write_answer", {}, project_id=1, stage="follow_up") == good
    assert '"made-up.pdf" is not a club file' in r.backend.prompts[1]
    r = runner(email("no.pdf"), email(""), knowledge=FakeKnowledge())
    with pytest.raises(AgentError, match="not a club file"):
        await r.run("write_answer", {}, project_id=1, stage="follow_up")


async def test_a_source_already_in_the_draft_stays_valid__FR_KB_02():
    r = runner(email("removed.pdf"), knowledge=FakeKnowledge())
    payload = {"previous": email("removed.pdf"), "comment": "shorter"}
    out = await r.run("revise_email", payload, project_id=1, stage="email")
    assert out["club_sources"][0]["file"] == "removed.pdf"


# --- the tool inside the Claude Agent SDK ---


async def search_ok(query, portfolio):
    return HITS if portfolio is None else []


async def test_tool_answer_has_text_and_file__TR_09():
    out = await search_answer(search_ok, {"query": "q"})
    assert json.loads(out["content"][0]["text"]) == HITS
    out = await search_answer(search_ok, {"query": "q", "portfolio": "Podcast"})
    assert out["content"][0]["text"] == "Nothing found."


async def test_failed_search_asks_for_a_placeholder__FR_KB_03():
    async def broken(query, portfolio):
        raise RuntimeError("index gone")

    out = await search_answer(broken, {"query": "q"})
    assert out["is_error"] and "[placeholder]" in out["content"][0]["text"]
    assert "index gone" not in out["content"][0]["text"]


def test_sdk_options_offer_only_the_club_tool__TR_09(tmp_path):
    backend, task = ClaudeSdkBackend(make_cfg()), load_tasks()["write_brief"]
    opts = backend.options(task, "m", None, tmp_path, search_ok)
    assert opts.allowed_tools == ["mcp__club__search_club_knowledge"]
    assert list(opts.mcp_servers) == ["club"] and opts.strict_mcp_config
    assert opts.env["VOYAGE_API_KEY"] == ""
    assert backend.options(task, "m", None, tmp_path).mcp_servers == {}
    assert club_server(search_ok)["type"] == "sdk"


def test_only_real_file_names_count_as_sources__FR_KB_02():
    allowed = {"CLAUDE.md", "profile.md"}
    assert source_problems(email("profile.md, Numbers", "CLAUDE.md (key facts)"), allowed) == []
    assert len(source_problems(email("old-profile.md", "x/CLAUDE.md", "file"), allowed)) == 3


async def test_words_from_the_input_are_not_sources__FR_KB_03():
    r = runner(email("profile"), email("Acme"), knowledge=FakeKnowledge())
    with pytest.raises(AgentError, match="not a club file"):
        payload = {"profile": {"company": "Acme"}}
        await r.run("write_answer", payload, project_id=1, stage="follow_up")
