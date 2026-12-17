"""Writer: the brief (FR-BRF-01), the outreach email and its revisions (FR-EML-01, 02,
04) and follow-ups (FR-FUP).

The email body ends at the closing line ("Best regards,"). The sign-off is added by
code when the email is sent (FR-GML-09), so anything the AI writes after the closing
line is cut off here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from agents.base import AgentRunner
from agents.matcher import selected_with_scores

STAGE_BRIEF = "brief"
STAGE_EMAIL = "email"
STAGE_FOLLOW_UP = "follow_up"

_CLOSING = re.compile(
    r"^\s*(best regards|kind regards|warm regards|regards|best wishes|yours sincerely|"
    r"sincerely|thank you|thanks|cheers)\s*,?\s*$",
    re.IGNORECASE,
)


def end_at_closing(body: str) -> str:
    """Keep the body up to and including the last closing line (FR-GML-09)."""
    lines = body.rstrip().split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if _CLOSING.match(lines[i]):
            return "\n".join(lines[: i + 1]).rstrip()
    return body.rstrip()


def _clean(email: dict) -> dict:
    return {**email, "body": end_at_closing(email["body"])}


# --- brief ---


def brief_check(portfolios: list[str]):
    def check(brief: dict) -> list[str]:
        named = [a["portfolio"] for a in brief.get("alignment", [])]
        if sorted(named) != sorted(portfolios):
            return [f"alignment needs one item for each of: {', '.join(portfolios)}"]
        return []

    return check


async def write_brief(
    runner: AgentRunner, project_id: int, profile: dict, ranking: dict, portfolios: list[str]
) -> dict:
    selected = selected_with_scores(ranking, portfolios)
    payload = {"profile": profile, "selected_portfolios": selected}
    brief = await runner.run(
        "write_brief",
        payload,
        project_id=project_id,
        stage=STAGE_BRIEF,
        check=brief_check(portfolios),
    )
    order = [s["portfolio"] for s in selected]  # top-ranked first, whatever the agent did
    brief["alignment"].sort(key=lambda a: order.index(a["portfolio"]))
    return brief


# --- outreach email ---


def outreach_check(top: str | None):
    def check(email: dict) -> list[str]:
        if top and top.lower() not in email.get("body", "").lower():
            return [f"the body must lead with the top portfolio, {top}, by name"]  # FR-EML-01
        return []

    return check


async def write_outreach(
    runner: AgentRunner,
    project_id: int,
    profile: dict,
    brief: dict,
    portfolios: list[str],
    to_name: str | None,
    cc: Iterable[str] = (),
    ranking: dict | None = None,
) -> dict:
    selected = (
        selected_with_scores(ranking or {}, portfolios)
        if ranking
        else [{"portfolio": p} for p in portfolios]
    )
    top = selected[0]["portfolio"] if selected else None
    payload = {
        "profile": profile,
        "brief": _public(brief),
        "selected_portfolios": selected,
        "to": {"name": to_name} if to_name else None,  # FR-EML-02
        "cc": list(cc),
    }
    email = await runner.run(
        "write_outreach",
        payload,
        project_id=project_id,
        stage=STAGE_EMAIL,
        check=outreach_check(top),
    )
    return _clean(email)


async def revise_email(runner: AgentRunner, project_id: int, email: dict, comment: str) -> dict:
    payload = {"previous": email, "comment": comment}  # FR-EML-04
    return _clean(
        await runner.run("revise_email", payload, project_id=project_id, stage=STAGE_EMAIL)
    )


# --- follow-ups ---


async def write_reminder(
    runner: AgentRunner,
    project_id: int,
    company: str,
    original: dict,
    number: int,
    thread: list[dict] | None = None,
) -> dict:
    payload = {
        "company": company,
        "thread": thread or [original],
        "reminder_number": number,
    }
    return _clean(
        await runner.run("write_reminder", payload, project_id=project_id, stage=STAGE_FOLLOW_UP)
    )


async def write_thank_you(
    runner: AgentRunner,
    project_id: int,
    company: str,
    reason: str,
    thread: list[dict] | None = None,
) -> dict:
    payload = {"company": company, "thread": thread or [], "reason": reason}
    return _clean(
        await runner.run("write_thank_you", payload, project_id=project_id, stage=STAGE_FOLLOW_UP)
    )


async def write_answer(
    runner: AgentRunner,
    project_id: int,
    company: str,
    question: str,
    thread: list[dict] | None = None,
) -> dict:
    payload = {"company": company, "thread": thread or [], "question": question}
    return _clean(
        await runner.run("write_answer", payload, project_id=project_id, stage=STAGE_FOLLOW_UP)
    )


def _public(output: dict) -> dict:
    """A saved output without the bot's own bookkeeping keys (e.g. _portfolios)."""
    return {k: v for k, v in output.items() if not k.startswith("_")}
