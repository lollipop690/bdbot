"""Researcher: the company profile with sources (FR-RES-01, FR-RES-02, TR-05)."""

from __future__ import annotations

from agents.base import AgentRunner

TASK = "research_company"
STAGE = "research"


async def research_company(
    runner: AgentRunner,
    project_id: int,
    company: str,
    website: str | None = None,
    criteria: str | None = None,
) -> dict:
    payload = {"company": {"name": company, "website": website}, "criteria": criteria or ""}
    profile = await runner.run(TASK, payload, project_id=project_id, stage=STAGE)
    profile["company"] = company  # the project's name for it, whatever the agent wrote
    return profile
