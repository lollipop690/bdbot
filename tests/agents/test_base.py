"""agents/base.py: the shared runner (TR-02 to TR-05, NFR-MAINT-01, 02, NFR-COST-01, NFR-INT-02).

No network and no paid calls: a fake backend stands in for the provider.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents import base
from agents.base import (
    RUNTIME_DIR,
    AgentError,
    AgentRunner,
    ClaudeSdkBackend,
    RawResult,
    Usage,
    load_schema,
    load_tasks,
    make_backend,
    result_from_message,
)
from config import Config

REPO_ROOT = RUNTIME_DIR.parent
GOOD_SCORES = {
    "scores": [
        {"portfolio": p, "score": s, "reason": "r"}
        for p, s in zip(
            ("Projects", "Podcast", "Hackathons", "Learning workshops"), (80, 60, 40, 20)
        )
    ],
    "note": "",
}


def make_cfg(**extra) -> Config:
    return Config(
        telegram_bot_token="t",
        anthropic_api_key="sk-test",
        token_encryption_key="k",
        allowlist_telegram_ids=(1,),
        mail_provider="gmail",
        **extra,
    )


class FakeBackend:
    provider = "fake"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts: list[str] = []
        self.calls: list[tuple] = []

    async def call(self, task, prompt, model, schema, search=None):
        self.prompts.append(prompt)
        self.calls.append((task.name, model, schema is not None))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, RawResult):
            return answer
        return RawResult(
            output=answer,
            usage=[Usage(model=model, input_tokens=10, output_tokens=5)],
            duration_ms=1200,
        )


def runner(*answers, usage=None):
    log = [] if usage is None else usage
    return AgentRunner(make_cfg(), FakeBackend(*answers), log.append), log


# --- runtime/ setup ---


def test_every_task_has_a_skill_and_a_schema_that_parses():
    tasks = load_tasks()
    assert tasks
    for task in tasks.values():
        assert (RUNTIME_DIR / ".claude" / "skills" / task.skill / "SKILL.md").is_file(), task.skill
        assert task.model_key in ("main", "fast")
        if task.schema_path:
            assert isinstance(load_schema(task.schema_path), dict)


# --- the runner ---


async def test_good_answer_is_returned_and_usage_logged__NFR_MAINT_01():
    r, usage = runner(GOOD_SCORES)
    out = await r.run("match_portfolios", {"profile": {}}, project_id=7, stage="match")
    assert out == GOOD_SCORES
    assert usage == [
        {
            "agent": "matcher",
            "provider": "fake",
            "model": "claude-sonnet-5-5",
            "input_tokens": 10,
            "output_tokens": 5,
            "cost_usd": None,
            "duration_ms": 1200,
            "project_id": 7,
            "stage": "match",
        }
    ]


async def test_prompt_names_skill_task_and_input_only():
    r, _ = runner(GOOD_SCORES)
    await r.run("match_portfolios", {"profile": {"company": "Acme"}}, project_id=1, stage="match")
    prompt = r.backend.prompts[0]
    assert prompt.startswith("Use the matcher skill. Task: match_portfolios.")
    assert '"company": "Acme"' in prompt


async def test_model_comes_from_agents_json__TR_04():
    r, _ = runner("Because the profile shows no podcasts.")
    await r.run("ranking_question", {"question": "Why?"}, project_id=1, stage="match")
    assert r.backend.calls == [("ranking_question", "claude-haiku-5-5", False)]


async def test_bad_answer_retried_once_with_the_problems():
    bad = {"scores": [], "note": ""}
    r, usage = runner(bad, GOOD_SCORES)
    out = await r.run("match_portfolios", {}, project_id=1, stage="match")
    assert out == GOOD_SCORES
    assert "Your previous answer had these problems" in r.backend.prompts[1]
    assert len(usage) == 2  # both calls cost tokens, both are logged


async def test_two_bad_answers_raise_agent_error__NFR_INT_02():
    r, usage = runner({"nope": 1}, {"nope": 2})
    with pytest.raises(AgentError) as err:
        await r.run("match_portfolios", {}, project_id=1, stage="match")
    assert err.value.agent == "matcher"
    assert "did not pass the checks" in err.value.message
    assert len(usage) == 2


async def test_python_check_problems_trigger_the_retry():
    r, _ = runner(GOOD_SCORES, GOOD_SCORES)
    calls = []

    def check(out):
        calls.append(out)
        return ["first time wrong"] if len(calls) == 1 else []

    await r.run("match_portfolios", {}, project_id=1, stage="match", check=check)
    assert "first time wrong" in r.backend.prompts[1]


async def test_json_text_answer_is_parsed():
    r, _ = runner("```json\n" + json.dumps(GOOD_SCORES) + "\n```")
    assert await r.run("match_portfolios", {}, project_id=1, stage="match") == GOOD_SCORES


async def test_service_error_is_not_retried():
    failed = RawResult(
        output=None, usage=[Usage(model="m", input_tokens=3)], error="error_max_turns"
    )
    r, usage = runner(failed, GOOD_SCORES)
    with pytest.raises(AgentError, match="returned an error"):
        await r.run("match_portfolios", {}, project_id=1, stage="match")
    assert len(r.backend.prompts) == 1 and usage[0]["input_tokens"] == 3


async def test_network_problem_becomes_agent_error_without_details():
    r, usage = runner(ConnectionError("secret-host:443 refused"))
    with pytest.raises(AgentError) as err:
        await r.run("match_portfolios", {}, project_id=1, stage="match")
    assert "secret-host" not in str(err.value)
    assert usage == []


async def test_unknown_task_raises():
    r, _ = runner()
    with pytest.raises(AgentError, match="not in runtime/agents.json"):
        await r.run("no_such_task", {}, project_id=1, stage="find")


async def test_usage_sink_failure_does_not_lose_the_answer():
    def broken(_):
        raise RuntimeError("db locked")

    r = AgentRunner(make_cfg(), FakeBackend(GOOD_SCORES), broken)
    assert await r.run("match_portfolios", {}, project_id=1, stage="match") == GOOD_SCORES


async def test_empty_plain_text_answer_is_a_problem():
    r, _ = runner("  ", "Fine now.")
    assert await r.run("ranking_question", {}, project_id=1, stage="match") == "Fine now."


# --- provider choice (NFR-MAINT-02) ---


def test_make_backend_uses_model_provider():
    assert isinstance(make_backend(make_cfg()), ClaudeSdkBackend)
    cfg = SimpleNamespace(model_provider="other")
    with pytest.raises(AgentError):
        make_backend(cfg)


# --- Claude Agent SDK backend: runtime/ only, never the repo root ---


def test_sdk_options_load_runtime_only__TR_05(tmp_path):
    backend = ClaudeSdkBackend(make_cfg())
    task = load_tasks()["find_companies"]
    opts = backend.options(task, "claude-sonnet-5-5", {"type": "object"}, tmp_path)
    assert opts.cwd == str(tmp_path)
    assert opts.setting_sources == ["project"]
    assert opts.skills == ["prospector"]
    assert opts.tools == ["WebSearch", "WebFetch", "Skill"]
    assert "Bash" in opts.disallowed_tools and "Write" in opts.disallowed_tools
    assert opts.output_format == {"type": "json_schema", "schema": {"type": "object"}}
    assert opts.env["ANTHROPIC_API_KEY"] == "sk-test"


def test_schemas_go_to_the_cli_without_the_draft_url__TR_05(tmp_path):
    """The agent CLI stops on "$schema" 2020-12 ("not a valid JSON Schema")."""
    backend = ClaudeSdkBackend(make_cfg())
    with_schema = [t for t in load_tasks().values() if t.schema_path]
    assert with_schema
    for task in with_schema:
        schema = base.load_schema(task.schema_path, base.RUNTIME_DIR)
        sent = backend.options(task, "m", schema, tmp_path).output_format["schema"]
        assert "$schema" not in sent
        assert sent == {k: v for k, v in schema.items() if k != "$schema"}


async def test_sdk_call_runs_in_a_copy_of_runtime_outside_the_repo(monkeypatch):
    import claude_agent_sdk

    seen = {}

    async def fake_query(*, prompt, options):
        cwd = Path(options.cwd)
        seen["cwd"] = cwd
        seen["has_runtime_claude_md"] = (cwd / "CLAUDE.md").is_file()
        seen["has_skills"] = (cwd / ".claude" / "skills" / "prospector" / "SKILL.md").is_file()
        yield SimpleNamespace(not_a_result=True)
        yield claude_agent_sdk.ResultMessage(
            subtype="success",
            duration_ms=50,
            duration_api_ms=40,
            is_error=False,
            num_turns=1,
            session_id="s",
            total_cost_usd=0.01,
            usage={"input_tokens": 1, "output_tokens": 2},
            result=None,
            structured_output={"companies": [], "note": "none"},
        )

    monkeypatch.setattr(claude_agent_sdk, "query", fake_query)
    backend = ClaudeSdkBackend(make_cfg())
    task = load_tasks()["find_companies"]
    raw = await backend.call(task, "p", "m", {"type": "object"})
    assert raw.output == {"companies": [], "note": "none"}
    assert seen["has_runtime_claude_md"] and seen["has_skills"]
    assert REPO_ROOT not in seen["cwd"].parents  # the root CLAUDE.md cannot load
    assert not seen["cwd"].exists()  # the copy is removed afterwards


def test_result_from_message_reads_model_usage_and_errors():
    msg = SimpleNamespace(
        model_usage={
            "claude-sonnet-5-5": {
                "inputTokens": 100,
                "outputTokens": 40,
                "cacheReadInputTokens": 5,
                "cacheCreationInputTokens": 0,
                "costUSD": 0.02,
            },
            "claude-haiku-5-5": {"inputTokens": 10, "outputTokens": 4, "costUSD": 0.001},
        },
        usage=None,
        total_cost_usd=0.021,
        is_error=False,
        subtype="success",
        duration_ms=900,
        structured_output={"a": 1},
        result="ignored",
    )
    raw = result_from_message(msg, "m", {"type": "object"})
    assert raw.output == {"a": 1} and raw.duration_ms == 900
    assert [(u.model, u.input_tokens, u.output_tokens) for u in raw.usage] == [
        ("claude-sonnet-5-5", 105, 40),
        ("claude-haiku-5-5", 10, 4),
    ]

    failed = SimpleNamespace(**{**msg.__dict__, "is_error": True, "subtype": "error_max_turns"})
    assert result_from_message(failed, "m", None).error == "error_max_turns"


async def test_rejected_api_key_is_named_to_the_user__NFR_INT_02(monkeypatch):
    """The SDK yields the failed result, then raises ResultError."""
    import claude_agent_sdk

    async def fake_query(*, prompt, options):
        yield claude_agent_sdk.ResultMessage(
            subtype="success",
            duration_ms=5,
            duration_api_ms=5,
            is_error=True,
            num_turns=1,
            session_id="s",
            result="API Error: 401",
            api_error_status=401,
        )
        raise claude_agent_sdk.ResultError("failed", exit_code=1)

    monkeypatch.setattr(claude_agent_sdk, "query", fake_query)
    usage = []
    r = AgentRunner(make_cfg(), ClaudeSdkBackend(make_cfg()), usage.append)
    with pytest.raises(AgentError, match="API key was not accepted"):
        await r.run("research_company", {}, project_id=1, stage="research")
    assert len(usage) == 1  # failed calls are logged too


def test_service_messages():
    assert "Wait a few minutes" in base.service_message(429)
    assert base.service_message(500) == "the AI service returned an error (500)"
    assert base.service_message(None) == "the AI service returned an error"


def test_runner_never_points_at_the_repo_root():
    assert base.RUNTIME_DIR.name == "runtime"
    assert base.RUNTIME_DIR != REPO_ROOT


def test_agent_cli_gets_no_other_bot_secrets(tmp_path):
    opts = ClaudeSdkBackend(make_cfg()).options(load_tasks()["find_companies"], "m", None, tmp_path)
    for name in ("TELEGRAM_BOT_TOKEN", "GMAIL_APP_PASSWORD", "TOKEN_ENCRYPTION_KEY"):
        assert opts.env[name] == ""


async def test_only_the_setup_files_are_copied(monkeypatch, tmp_path):
    import shutil

    import claude_agent_sdk

    runtime = tmp_path / "runtime"
    shutil.copytree(RUNTIME_DIR, runtime)
    (runtime / "club_materials").mkdir()
    (runtime / "club_materials" / "big.pdf").write_bytes(b"x")
    seen = {}

    async def fake_query(*, prompt, options):
        seen["names"] = sorted(p.name for p in Path(options.cwd).iterdir())
        yield claude_agent_sdk.ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="s",
            total_cost_usd=0,
            usage={},
            result="ok",
        )
        seen["drained"] = True

    monkeypatch.setattr(claude_agent_sdk, "query", fake_query)
    task = load_tasks(runtime)["ranking_question"]
    raw = await ClaudeSdkBackend(make_cfg(), runtime).call(task, "p", "m", None)
    assert raw.output == "ok" and seen["drained"]  # the stream is read to its end
    assert seen["names"] == [".claude", "CLAUDE.md", "agents.json", "schemas"]
