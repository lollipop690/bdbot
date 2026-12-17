"""orchestrator/ai.py: real agents are built from config and every call is saved in
usage_log with project and stage (NFR-COST-01, NFR-MAINT-01, NFR-MAINT-02)."""

from __future__ import annotations

import json

from agents import base
from agents.team import ClaudeAgents
from orchestrator.ai import make_agents
from tests.agents.test_base import GOOD_SCORES, FakeBackend
from tools import data


async def test_agent_calls_are_saved_in_usage_log(conn, cfg, monkeypatch):
    monkeypatch.setitem(base.BACKENDS, "claude", lambda c: FakeBackend(GOOD_SCORES))
    agents = make_agents(cfg, conn)
    assert isinstance(agents, ClaudeAgents)
    project = data.create_project(conn, "P", 111, "Keane")
    await agents.match_portfolios(project.id, {"company": "Acme"})
    row = conn.execute("SELECT * FROM usage_log").fetchone()
    assert (row["project_id"], row["agent"], row["stage"], row["provider"]) == (
        project.id,
        "matcher",
        "match",
        "fake",
    )
    assert row["input_tokens"] == 10 and row["duration_ms"] == 1200
    assert json.dumps(dict(row))  # plain values only


def test_build_app_uses_the_real_agents(cfg, conn):
    from bot.main import build_app

    app = build_app(cfg, conn)
    assert isinstance(app.bot_data["agents"], ClaudeAgents)
