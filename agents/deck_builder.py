"""Deck Builder: typed slides for the club template, agenda and talking points
(FR-PIT-01), and edits to named slides only (FR-PIT-02). The .pptx is made from the
slides in Stage 7."""

from __future__ import annotations

from agents.base import AgentRunner

STAGE = "pitch"
MEETING_MINUTES = 30
ONCE = ("title", "about", "thank_you")


def deck_problems(deck: dict, minutes: int | None) -> list[str]:
    slides = deck.get("slides", [])
    problems = []
    if [s["number"] for s in slides] != list(range(1, len(slides) + 1)):
        problems.append("number the slides 1, 2, 3 ... in order")
    if slides and slides[0]["type"] != "title":
        problems.append("slide 1 must be the title slide")
    if slides and slides[-1]["type"] != "thank_you":
        problems.append("the last slide must be the thank_you slide")
    for kind in ONCE:
        if sum(s["type"] == kind for s in slides) > 1:
            problems.append(f"use the {kind} slide once only")
    if minutes is not None:
        total = sum(a["minutes"] for a in deck.get("agenda", []))
        if total != minutes:
            problems.append(f"agenda minutes add up to {total}, not {minutes}")
    return problems


async def build_deck(
    runner: AgentRunner,
    project_id: int,
    profile: dict,
    brief: dict,
    portfolios: list[str],
    email_sent: dict | None = None,
    minutes: int = MEETING_MINUTES,
) -> dict:
    payload = {
        "profile": profile,
        "brief": {k: v for k, v in brief.items() if not k.startswith("_")},
        "selected_portfolios": portfolios,  # top first (set by the orchestrator)
        "email_sent": email_sent,
        "meeting_length_minutes": minutes,
    }
    deck = await runner.run(
        "build_deck",
        payload,
        project_id=project_id,
        stage=STAGE,
        check=lambda d: deck_problems(d, minutes),
    )
    deck["changed_slides"] = [s["number"] for s in deck["slides"]]
    return deck


async def edit_deck(
    runner: AgentRunner, project_id: int, deck: dict, request: str, slides: list[int]
) -> dict:
    """FR-PIT-02. The orchestrator keeps every slide not named exactly as it was."""
    previous = {k: v for k, v in deck.items() if not k.startswith("_")}
    numbers = [s["number"] for s in previous.get("slides", [])]

    def check(new: dict) -> list[str]:
        if [s["number"] for s in new.get("slides", [])] != numbers:
            return ["keep the same slides and numbers; change only the named slides"]
        return []

    payload = {"previous": previous, "instruction": request, "slides_named": slides}
    return await runner.run("edit_deck", payload, project_id=project_id, stage=STAGE, check=check)
