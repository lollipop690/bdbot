"""Stages 0-1: choose the company (find one or type one), with the duplicate check.

FR-MENU-03 (Find a company / I have a company), FR-FIND-01 to 05 (search rounds),
FR-DUP-01 to 03 (warning on Select and typed names), FR-NAV-03 (a new company
deletes the old company's later outputs: tools.data.set_company).
"""

from __future__ import annotations

from orchestrator import filing
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Screen, btn, screen
from orchestrator.stages import STAGE_LABELS, STATUS_LABELS, Stage
from storage.models import Project, StageOutput
from tools import data

MAX_CRITERIA = 300
MAX_RESULTS = 10  # FR-FIND-01

ASK_CRITERIA = (
    "Stage 1: Find. Type what kind of company to look for, e.g. AI infrastructure in Singapore."
)
ASK_COMPANY = "Type the company name."
CRITERIA_TOO_LONG = f"That is too long ({MAX_CRITERIA} characters at most). Type it shorter."
COMPANY_TOO_LONG = (
    f"That name is too long ({data.MAX_COMPANY_NAME} characters at most). Type a shorter name."
)
SEARCH_AGAIN_TEXT = "Search again with the same criteria, or type new ones?"


def how_screen(project: Project, intro: str = "") -> Screen:
    """FR-MENU-03: Find a company or have one?"""
    head = f"{intro}\n\n" if intro else ""
    return screen(
        f'{head}Project "{project.name}": find a company or have one?',
        [btn(s.FIND_ONE, s.HOW, project.id, "find")],
        [btn(s.HAVE_ONE, s.HOW, project.id, "have")],
        [btn(s.CANCEL, s.CANCEL_ACT, project.id)],
    )


def _earlier_projects_text(projects: list[Project]) -> str:
    """FR-DUP-01: each earlier project with owner, stage and status."""
    return "\n".join(
        f'  - "{p.name}" (owner: {p.owner_name}, stage: {STAGE_LABELS.get(p.stage, p.stage)}, '
        f"status: {STATUS_LABELS.get(p.status, p.status)})"
        for p in projects
    )


def companies_screen(ctx: Ctx, project: Project, out: StageOutput) -> Screen:
    """FR-FIND-01, 02: the round's companies, those in earlier projects marked."""
    content = out.content
    companies = content.get("companies", [])
    lines = [
        f"Stage 1: Find. Round {content.get('round', out.version)}: {content.get('criteria', '')}"
    ]
    rows = []
    if not companies:
        lines.append("\nNo new companies found. Search again or type a company name.")
    for i, c in enumerate(companies):
        lines.append(f"\n{i + 1}. {c['name']}: {c.get('description', '')}")
        lines.append(f"   Why: {c.get('fit_reason', '')}")
        if c.get("source_url"):
            lines.append(f"   Source: {c['source_url']}")
        earlier = data.find_duplicates(ctx.conn, c["name"], exclude_project_id=project.id)
        if earlier:
            lines.append("   ⚠ Already in earlier projects:\n" + _earlier_projects_text(earlier))
        rows.append(
            [
                btn(
                    f"{s.SELECT} {i + 1}. {s.short(c['name'], 30)}",
                    s.PICK,
                    project.id,
                    out.version,
                    i,
                )
            ]
        )
    if content.get("note"):
        lines.append(f"\nNote: {content['note']}")
    rows.append([btn(s.SEARCH_AGAIN, s.AGAIN, project.id)])  # FR-FIND-05: always offered
    rows.append(
        [btn(s.HAVE_ONE, s.HOW, project.id, "have"), btn(s.CANCEL, s.CANCEL_ACT, project.id)]
    )
    return screen("\n".join(lines), *rows)


def stage1_screen(ctx: Ctx, project: Project, intro: str = "") -> Screen:
    """Stage 1 again (Resume or Back): the latest round if there is one (FR-NAV-02)."""
    last = data.latest_output(ctx.conn, project.id, "search_round")
    if last is None:
        return how_screen(project, intro)
    found = companies_screen(ctx, project, last)
    return Screen(f"{intro}\n\n{found.text}" if intro else found.text, found.buttons)


async def on_how(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    choice = args[0] if args else ""
    if choice == "find":
        last = data.latest_output(ctx.conn, project.id, "search_round")
        if last is not None:  # FR-NAV-02: reuse the saved round
            return [companies_screen(ctx, project, last)]
        ctx.await_text(project.id, "criteria")
        return [screen(ASK_CRITERIA)]
    if choice == "have":
        ctx.await_text(project.id, "company")
        return [screen(ASK_COMPANY)]
    return [screen(s.STALE)]


async def run_search(ctx: Ctx, project: Project, criteria: str) -> list[Screen]:
    """One search round (FR-FIND-01). Companies shown before are left out (FR-FIND-04)."""
    rounds = data.output_versions(ctx.conn, project.id, "search_round")
    exclude = [c["name"] for r in rounds for c in r.content.get("companies", [])]
    previous = [
        x.company
        for x in data.list_projects(ctx.conn, owner_id=ctx.user_id)
        if x.company and x.id != project.id
    ]
    result = await ctx.agents.find_companies(project.id, criteria, exclude, previous)
    shown = data.shown_keys(ctx.conn, project.id)
    companies, keys = [], set()
    for c in result.get("companies", []):
        key = data.company_key(c.get("name", ""))
        if key and key not in shown and key not in keys:  # enforced here, not only by the agent
            companies.append(c)
            keys.add(key)
    companies = companies[:MAX_RESULTS]
    out = data.save_output(
        ctx.conn,
        project.id,
        "search_round",
        {
            "round": len(rounds) + 1,
            "criteria": criteria,
            "companies": companies,
            "note": result.get("note", ""),
        },
    )
    data.add_shown(ctx.conn, project.id, [c["name"] for c in companies])
    if project.stage == Stage.DRAFT:
        project = data.set_stage(ctx.conn, project.id, Stage.FIND)
    ctx.open(project.id)
    return [companies_screen(ctx, project, out)]


async def on_criteria_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    if len(text) > MAX_CRITERIA:
        return [screen(CRITERIA_TOO_LONG)]  # still waiting
    return await run_search(ctx, project, text)


async def on_again(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """FR-FIND-03: Search again with the same or new criteria; no round limit (FR-FIND-05)."""
    choice = args[0] if args else ""
    last = data.latest_output(ctx.conn, project.id, "search_round")
    if choice == "same" and last is not None:
        return await run_search(ctx, project, last.content.get("criteria", ""))
    if choice == "new" or (choice == "same" and last is None):
        ctx.await_text(project.id, "criteria")
        return [screen(ASK_CRITERIA)]
    rows = [[btn(s.NEW_CRITERIA, s.AGAIN, project.id, "new")]]
    if last is not None:
        rows.insert(0, [btn(s.SAME_CRITERIA, s.AGAIN, project.id, "same")])
    return [screen(SEARCH_AGAIN_TEXT, *rows)]


async def on_pick(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Select on a company in a round (FR-DUP-01: checked like a typed name)."""
    try:
        version, index = int(args[0]), int(args[1])
    except (IndexError, ValueError):
        return [screen(s.STALE)]
    rounds = {r.version: r for r in data.output_versions(ctx.conn, project.id, "search_round")}
    companies = rounds[version].content.get("companies", []) if version in rounds else []
    if not 0 <= index < len(companies):
        return [screen(s.STALE)]
    return await choose_company(ctx, project, companies[index]["name"], "list")


async def on_company_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    name = " ".join(text.split())
    if len(name) > data.MAX_COMPANY_NAME:
        return [screen(COMPANY_TOO_LONG)]  # still waiting
    return await choose_company(ctx, project, name, "name")


async def choose_company(ctx: Ctx, project: Project, name: str, source: str) -> list[Screen]:
    """FR-DUP-01: check against all earlier projects, cancelled ones included."""
    earlier = data.find_duplicates(ctx.conn, name, exclude_project_id=project.id)
    if not earlier:
        return await link_company(ctx, project, name, [])
    ctx.set_pending(project.id, {"company": name, "from": source})
    text = (
        f"{name} is already in earlier projects:\n{_earlier_projects_text(earlier)}\n\n"
        "Proceed anyway or choose another?"
    )
    return [
        screen(
            text,
            [btn(s.PROCEED_ANYWAY, s.DUP, project.id, "go")],  # FR-DUP-02
            [btn(s.CHOOSE_ANOTHER, s.DUP, project.id, "other")],
        )
    ]


async def on_dup(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    name, source = ctx.pending.get("company"), ctx.pending.get("from")
    if not name:
        return [screen(s.STALE)]
    if args and args[0] == "go":
        earlier = data.find_duplicates(ctx.conn, name, exclude_project_id=project.id)
        return await link_company(ctx, project, name, [p.id for p in earlier])  # FR-DUP-03
    if args and args[0] == "other":  # FR-DUP-02: back to the list or the name entry
        ctx.open(project.id)
        last = data.latest_output(ctx.conn, project.id, "search_round")
        if source == "list" and last is not None:
            return [companies_screen(ctx, project, last)]
        ctx.await_text(project.id, "company")
        return [screen(ASK_COMPANY)]
    return [screen(s.STALE)]


async def link_company(
    ctx: Ctx, project: Project, name: str, duplicate_of: list[int]
) -> list[Screen]:
    """Link the company and go to stage 2. A different company deletes the old one's
    later outputs (FR-NAV-03); the same company keeps them (FR-NAV-02)."""
    from orchestrator import outreach  # stage 2 lives there

    old = project.company
    changed = old is not None and data.company_key(old) != data.company_key(name)
    project = data.set_company(ctx.conn, project.id, name, duplicate_of)
    ctx.open(project.id)
    notes = []
    if duplicate_of:
        linked = ", ".join(f'"{p.name}"' for p in data.linked_projects(ctx.conn, project.id))
        notes.append(f"Marked as a duplicate, linked to {linked}.")
    if changed:
        notes.append(f"New company: the saved work for {old} was deleted.")
        warning = await filing.delete_files(ctx, project.id)  # FR-NAV-03
        if warning:
            notes.append(warning)
    return await outreach.enter_research(ctx, project, "\n".join(notes))
