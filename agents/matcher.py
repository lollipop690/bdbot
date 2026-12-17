"""Matcher: score the four portfolios and answer questions about the ranking
(FR-MAT-01, FR-MAT-05, FR-MAT-06). Sorting, pre-selection and the 50% rule are in
the orchestrator."""

from __future__ import annotations

import re

from agents.base import AgentRunner

PORTFOLIOS = ("Projects", "Podcast", "Hackathons", "Learning workshops")
STAGE = "match"
MAX_SENTENCES = 4  # FR-MAT-06: 2 to 4 sentences (Keane, 2026-12-17)


def check(result: dict) -> list[str]:
    named = [s["portfolio"] for s in result.get("scores", [])]
    if sorted(named) != sorted(PORTFOLIOS):
        return ["score each of the four portfolios exactly once"]
    return []


def selected_with_scores(ranking: dict, portfolios: list[str]) -> list[dict]:
    """The selected portfolios with score and reason, top-ranked first."""
    by_name = {s["portfolio"]: s for s in ranking.get("scores", [])}
    chosen = [by_name.get(p, {"portfolio": p, "score": 0, "reason": ""}) for p in portfolios]
    return sorted(
        chosen,
        key=lambda s: (
            -s["score"],
            PORTFOLIOS.index(s["portfolio"]) if s["portfolio"] in PORTFOLIOS else 9,
        ),
    )


def first_sentences(text: str, limit: int = MAX_SENTENCES) -> str:
    parts = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    return " ".join(parts[:limit])


async def match_portfolios(runner: AgentRunner, project_id: int, profile: dict) -> dict:
    return await runner.run(
        "match_portfolios", {"profile": profile}, project_id=project_id, stage=STAGE, check=check
    )


async def ranking_question(
    runner: AgentRunner,
    project_id: int,
    question: str,
    ranking: dict,
    profile: dict | None = None,
) -> str:
    payload = {"question": question, "scores": ranking.get("scores", []), "profile": profile or {}}
    answer = await runner.run("ranking_question", payload, project_id=project_id, stage=STAGE)
    return first_sentences(answer)
