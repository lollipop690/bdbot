"""Prospector: 5 to 10 companies for the user's criteria (FR-FIND-01, FR-FIND-04, TR-05)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from agents.base import AgentRunner

TASK = "find_companies"
STAGE = "find"
MIN_COMPANIES = 5  # FR-FIND-01: 5 to 10 (the schema caps at 10)


def name_key(name: str) -> str:
    """Loose name match: "GXS Bank Pte. Ltd." == "GXS Bank"."""
    words = re.sub(r"[^\w\s]", " ", name.casefold()).split()
    while words and words[-1] in {"pte", "ltd", "limited", "inc", "llc", "co", "corp", "plc"}:
        words.pop()
    return " ".join(words)


def check(result: dict) -> list[str]:
    found = result.get("companies", [])
    if len(found) < MIN_COMPANIES and not result.get("note", "").strip():
        return [f"only {len(found)} companies: return 5 to 10, or say why in note"]
    return []


async def find_companies(
    runner: AgentRunner,
    project_id: int,
    criteria: str,
    exclude: list[str],
    previous_projects: Iterable[str] = (),
) -> dict:
    payload = {
        "criteria": criteria,
        "exclude": list(exclude),
        "previous_projects": list(previous_projects),
    }
    result = await runner.run(TASK, payload, project_id=project_id, stage=STAGE, check=check)
    skip = {name_key(n) for n in exclude}  # FR-FIND-04: never show a company twice
    result["companies"] = [c for c in result["companies"] if name_key(c["name"]) not in skip]
    return result
