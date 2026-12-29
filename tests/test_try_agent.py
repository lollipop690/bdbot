"""scripts/try_agent.py asks before any paid call and runs the agents in order.
Fake backend only: no network, no cost."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from agents.base import RawResult, Usage
from tests.agents.test_base import make_cfg

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "agents"
spec = importlib.util.spec_from_file_location("try_agent", ROOT / "scripts" / "try_agent.py")
try_agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(try_agent)


class ByTask:
    provider = "fake"

    def __init__(self):
        self.tasks: list[str] = []

    async def call(self, task, prompt, model, schema, search=None):
        self.tasks.append(task.name)
        path = FIX / f"{task.name}.json"
        out = json.loads(path.read_text()) if path.exists() else "Short answer."
        if task.name == "write_brief":  # the script selects the top portfolio only
            out["alignment"] = out["alignment"][:1]
        return RawResult(out, [Usage(model, 10, 5, 0.001)], 1000)


def test_no_means_no_call(capsys):
    backend = ByTask()
    code = try_agent.main(["find", "AI"], ask=lambda _: "no", cfg=make_cfg(), backend=backend)
    assert code == 1 and backend.tasks == []
    assert "Nothing was run" in capsys.readouterr().out


def test_company_runs_six_agents_in_order(capsys):
    backend = ByTask()
    code = try_agent.main(
        ["company", "Kestrel AI Labs"], ask=lambda _: "yes", cfg=make_cfg(), backend=backend
    )
    assert code == 0
    assert backend.tasks == [
        "research_company",
        "match_portfolios",
        "write_brief",
        "find_contacts",
        "write_outreach",
        "build_deck",
    ]
    out = capsys.readouterr().out
    assert "=== Deck Builder ===" in out and "Total: $0.0060 over 6" in out


def test_wrong_arguments_show_usage(capsys):
    assert try_agent.main([], ask=lambda _: "yes", cfg=make_cfg(), backend=ByTask()) == 2
