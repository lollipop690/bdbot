"""Stages 2-6: research, match, brief, recipients and email draft, pitch deck.

Nothing moves to the next stage until the matching button is pressed (FR-RES-03,
FR-BRF-03). Saved outputs are reused on Back and Resume (FR-NAV-02); new portfolios
make new versions of the brief, draft and deck and keep the old ones (FR-NAV-03).
Sending is in orchestrator/sending.py.
"""

from __future__ import annotations

import re

from orchestrator import filing
from orchestrator import screens as s
from orchestrator.context import Ctx
from orchestrator.screens import Screen, btn, screen
from orchestrator.stages import MIN_FIT, PORTFOLIOS, Stage, can_move
from storage.models import Email, Project, StageOutput
from tools import data

MAX_COMMENT = 1000
SELECT_ONE = "Select at least one portfolio first: press Edit."  # FR-MAT-04
NO_SUITABLE = (
    f"No suitable portfolio: no score reaches {MIN_FIT}%. Cancel is suggested."  # FR-MAT-05
)
ASK_TO = "Type the To address (several: separate them with commas)."
ASK_CC = "Type the CC address to add (several: separate them with commas)."
NEED_TO = "Add a To address first: press Change To or Find contacts."  # FR-CON-02
ASK_FOCUS = "Type the role or team to look for, e.g. head of partnerships."
ASK_CONTACT = (
    "Type the contact on one line, separated by commas: name, role, email, LinkedIn link. "
    "Role and LinkedIn are optional. E.g. Jamie Tan, Head of Partnerships, jamie@acme.com, "
    "https://www.linkedin.com/in/jamietan"
)
CONTACT_NEEDS = (
    "I need at least a name and an email address, separated by a comma. Type it again."
)
ASK_REFINE = "Type how to change the draft, e.g. shorter, or mention our hackathon."
ASK_DECK_EDIT = "Type the change and name the slides, e.g. Slide 4: add dates."
NAME_SLIDES = "Name the slides to change, e.g. Slide 4: add dates. Type it again."
TOO_LONG = f"That is too long ({MAX_COMMENT} characters at most). Type it shorter."
LATER_TEXT = (
    "Paused. The project waits at stage 6. To build the deck later: /start > "
    "Existing outreach project > Resume."
)


class MoveRefused(Exception):
    """A stage move that the stage rules do not allow."""


def check_move(project: Project, stage: Stage) -> None:
    """Refuse a move the stage rules do not allow, before any AI call is made."""
    if project.stage != stage and not can_move(project.stage, stage, project.cancelled_at_stage):
        raise MoveRefused(f"{project.stage} -> {stage}")


def move(ctx: Ctx, project: Project, stage: Stage) -> Project:
    """Move after the stage's output is saved, so a failed AI step changes nothing
    (NFR-INT-02)."""
    if project.stage == stage:
        return project
    check_move(project, stage)
    return data.set_stage(ctx.conn, project.id, stage)


def _content(ctx: Ctx, project: Project, kind: str) -> dict:
    out = data.latest_output(ctx.conn, project.id, kind)
    return out.content if out else {}


def ranked_portfolios(ctx: Ctx, project: Project) -> list[str]:
    """The selected portfolios, top-ranked first (FR-EML-01, deck order)."""
    order = [x["portfolio"] for x in sorted_scores(_content(ctx, project, "ranking"))]
    return sorted(project.portfolios, key=lambda p: order.index(p) if p in order else 9)


def company_hints(ctx: Ctx, project: Project) -> dict:
    """Website and search words for the chosen company, if it came from a search round."""
    key = data.company_key(project.company or "")
    for r in reversed(data.output_versions(ctx.conn, project.id, "search_round")):
        for c in r.content.get("companies", []):
            if data.company_key(c.get("name", "")) == key:
                return {"website": c.get("website"), "criteria": r.content.get("criteria")}
    return {}


def _nav_row(project: Project, back: bool = True) -> list:
    row = [btn(s.BACK, s.BACK_ACT, project.id)] if back else []
    return [*row, btn(s.CANCEL, s.CANCEL_ACT, project.id)]  # FR-NAV-04


def _with_intro(intro: str, text: str) -> str:
    return f"{intro}\n\n{text}" if intro else text


# --- Stage 2: Research ---


def profile_text(project: Project, out: StageOutput) -> str:
    """The company profile (FR-RES-01, 02), also shown read-only under Documents."""
    p = out.content
    sources = "\n".join(f"  - {x['fact']}: {x['url']}" for x in p.get("sources", []))
    check = s.items(p.get("check_these"))
    text = (
        f"Stage 2: Research. {project.company}\n\n"
        f"Industry: {s.or_not_sure(p.get('industry'))}\n"
        f"What they do: {s.or_not_sure(p.get('what_they_do'))}\n"
        f"Products: {s.items(p.get('products'))}\n"
        f"Tech: {s.items(p.get('tech'))}\n"
        f"Key projects: {s.items(p.get('key_projects'))}\n"
        f"Student programmes: {s.items(p.get('student_programmes'))}\n\n"
        f"Sources:\n{sources or '  [none found]'}\n"
        f"Please check these key facts: {check}"  # FR-RES-02
    )
    if p.get("note"):
        text += f"\nNote: {p['note']}"
    return text


def research_screen(project: Project, out: StageOutput, intro: str = "") -> Screen:
    return screen(
        _with_intro(intro, profile_text(project, out)),
        [btn(s.CONTINUE, s.NEXT, project.id, Stage.RESEARCH)],  # FR-RES-03
        _nav_row(project),
    )


async def enter_research(ctx: Ctx, project: Project, intro: str = "") -> list[Screen]:
    check_move(project, Stage.RESEARCH)
    out = data.latest_output(ctx.conn, project.id, "profile")
    if out is None:
        profile = await ctx.agents.research_company(
            project.id, project.company, **company_hints(ctx, project)
        )
        out = data.save_output(ctx.conn, project.id, "profile", profile)
    project = move(ctx, project, Stage.RESEARCH)
    return [research_screen(project, out, intro)]


# --- Stage 3: Match ---


def sorted_scores(ranking: dict) -> list[dict]:
    """FR-MAT-01: high to low; ties in the club's portfolio order."""
    scores = ranking.get("scores", [])
    order = {p: i for i, p in enumerate(PORTFOLIOS)}
    return sorted(scores, key=lambda x: (-x["score"], order.get(x["portfolio"], 9)))


def ranking_lines(project: Project, out: StageOutput) -> list[str]:
    """The portfolio scores, high to low, selected ones marked (FR-MAT-01, 02, 05)."""
    scores = sorted_scores(out.content)
    lines = [f"Stage 3: Match. Portfolio fit for {project.company}:"]
    for x in scores:
        mark = "✅" if x["portfolio"] in project.portfolios else "▫️"
        lines.append(f"{mark} {x['portfolio']} {x['score']}%: {x['reason']}")
    if not any(x["score"] >= MIN_FIT for x in scores):
        lines.append(f"\n{NO_SUITABLE}")
    return lines


def ranking_screen(
    project: Project, out: StageOutput, intro: str = "", edit: bool = False
) -> Screen:
    scores = sorted_scores(out.content)
    lines = ranking_lines(project, out)
    low = not any(x["score"] >= MIN_FIT for x in scores)
    chosen = ", ".join(project.portfolios) or "none"
    lines.append(f"\nSelected: {chosen}. Approve the selection, or Edit to add or remove.")
    lines.append("You can also type a question, e.g. Why not Projects?")  # FR-MAT-06
    rows = []
    if low:
        rows.append([btn(s.CANCEL_SUGGESTED, s.CANCEL_ACT, project.id)])
    rows.append([btn(s.APPROVE, s.APPROVE_PF, project.id), btn(s.EDIT, s.EDIT_PF, project.id)])
    rows.append(_nav_row(project, back=True) if not low else [btn(s.BACK, s.BACK_ACT, project.id)])
    return screen(_with_intro(intro, "\n".join(lines)), *rows, edit=edit)


async def enter_match(ctx: Ctx, project: Project, intro: str = "") -> list[Screen]:
    check_move(project, Stage.MATCH)
    out = data.latest_output(ctx.conn, project.id, "ranking")
    if out is None:
        ranking = await ctx.agents.match_portfolios(project.id, _content(ctx, project, "profile"))
        out = data.save_output(ctx.conn, project.id, "ranking", ranking)
    project = move(ctx, project, Stage.MATCH)
    if not project.portfolios and sorted_scores(out.content):  # FR-MAT-02: top pre-selected
        top = sorted_scores(out.content)[0]["portfolio"]
        project = data.set_portfolios(ctx.conn, project.id, [top])
    return [ranking_screen(project, out, intro)]


def edit_portfolios_screen(project: Project) -> Screen:
    """FR-MAT-03: add or remove; one or more."""
    rows = [
        [btn(("✅ " if p in project.portfolios else "▫️ ") + p, s.TOGGLE_PF, project.id, i)]
        for i, p in enumerate(PORTFOLIOS)
    ]
    rows.append([btn(s.DONE, s.DONE_PF, project.id)])
    return screen("Tap a portfolio to add or remove it, then press Done.", *rows, edit=True)


async def on_edit_portfolios(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    return [edit_portfolios_screen(project)]


async def on_toggle(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    try:
        name = PORTFOLIOS[int(args[0])]
    except (IndexError, ValueError):
        return [screen(s.STALE)]
    chosen = [p for p in project.portfolios if p != name]
    if name not in project.portfolios:
        chosen = [p for p in PORTFOLIOS if p in [*chosen, name]]
    project = data.set_portfolios(ctx.conn, project.id, chosen)
    return [edit_portfolios_screen(project)]


async def on_done_portfolios(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    out = data.latest_output(ctx.conn, project.id, "ranking")
    if out is None:
        return await enter_match(ctx, project)
    return [ranking_screen(project, out, edit=True)]


async def on_approve(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    if not project.portfolios:  # FR-MAT-04
        out = data.latest_output(ctx.conn, project.id, "ranking")
        rest = [ranking_screen(project, out)] if out else []
        return [screen(SELECT_ONE), *rest]
    return await enter_brief(ctx, project)


async def on_ranking_question(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    """FR-MAT-06: a free-text question about the ranking (2 to 4 sentences)."""
    if len(text) > MAX_COMMENT:
        return [screen(TOO_LONG)]
    out = data.latest_output(ctx.conn, project.id, "ranking")
    answer = await ctx.agents.ranking_question(
        project.id, text, out.content if out else {}, _content(ctx, project, "profile")
    )
    return [screen(answer)] + ([ranking_screen(project, out)] if out else [])


# --- Stage 4: Brief ---


def brief_text(project: Project, out: StageOutput) -> str:
    """The one-page brief (FR-BRF-01), also shown read-only under Documents."""
    b = out.content
    align = "\n".join(f"  - {a['portfolio']}: {a['how']}" for a in b.get("alignment", []))
    text = (
        f"Stage 4: Brief (version {out.version}). {project.company}\n\n"
        f"Industry: {s.or_not_sure(b.get('industry'))}\n"
        f"What they do: {s.or_not_sure(b.get('what_they_do'))}\n"
        f"How we align:\n{align or '  [not sure]'}\n"
        f"Key projects: {s.items(b.get('key_projects'))}\n"
        f"Suggested angle: {s.or_not_sure(b.get('suggested_angle'))}"
    )
    if out.version > 1:
        text += "\n\nEarlier versions are kept."
    if b.get("note"):
        text += f"\nNote: {b['note']}"
    return text + s.club_facts(b.get("club_sources"), "PDF")  # FR-KB-02


def brief_screen(project: Project, out: StageOutput) -> Screen:
    text = brief_text(project, out)
    text += "\nPress Understand to go on."
    return screen(
        text,
        [btn(s.UNDERSTAND, s.NEXT, project.id, Stage.BRIEF)],  # FR-BRF-03
        _nav_row(project),
    )


async def enter_brief(ctx: Ctx, project: Project) -> list[Screen]:
    check_move(project, Stage.BRIEF)
    out = data.latest_output(ctx.conn, project.id, "brief")
    # FR-NAV-02/03: reuse the brief made for these portfolios; otherwise a new version.
    if out is None or out.content.get("_portfolios") != project.portfolios:
        profile = data.latest_output(ctx.conn, project.id, "profile")
        ranking = data.latest_output(ctx.conn, project.id, "ranking")
        brief = await ctx.agents.write_brief(
            project.id,
            profile.content if profile else {},
            ranking.content if ranking else {},
            project.portfolios,
        )
        out = data.save_output(
            ctx.conn, project.id, "brief", {**brief, "_portfolios": project.portfolios}
        )
    project = move(ctx, project, Stage.BRIEF)
    # FR-BRF-02: the PDF first, so the buttons stay on the last message.
    pdf = await filing.file_screen(ctx, project, out, filing.BRIEF_PDF)
    return [pdf, brief_screen(project, out)]


async def on_next(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Continue (stage 2) and Understand (stage 4)."""
    if not args or args[0] != project.stage:
        return [screen(s.CLOSED)]
    if project.stage == Stage.RESEARCH:
        return await enter_match(ctx, project)
    if project.stage == Stage.BRIEF:
        return await enter_email(ctx, project)
    return [screen(s.CLOSED)]


# --- Stage 5: recipients and the outreach draft ---


def recipients_screen(project: Project, intro: str = "") -> Screen:
    """FR-CON-01: To and CC before the first draft."""
    to = ", ".join(project.to) or "(none)"
    cc = ", ".join(project.cc) or "(none)"
    text = f"Stage 5: Email. Recipients\nTo: {to}\nCC: {cc}"
    return screen(
        _with_intro(intro, text),
        [
            btn(s.CHANGE_TO, s.RECIPIENTS, project.id, "to"),
            btn(s.ADD_CC, s.RECIPIENTS, project.id, "cc"),
            btn(s.CLEAR_CC, s.RECIPIENTS, project.id, "clear"),
        ],
        [
            btn(s.FIND_CONTACTS, s.RECIPIENTS, project.id, "find"),
            btn(s.ADD_CONTACT, s.RECIPIENTS, project.id, "add"),
        ],
        [btn(s.CONTINUE, s.RECIPIENTS, project.id, "go")],
        _nav_row(project),
    )


async def enter_email(ctx: Ctx, project: Project) -> list[Screen]:
    project = move(ctx, project, Stage.EMAIL)
    if not project.to:
        return [recipients_screen(project)]
    return [await outreach_draft(ctx, project)]


async def on_recipients(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    choice = args[0] if args else ""
    if choice == "to":
        ctx.await_text(project.id, "to_address")
        return [screen(ASK_TO)]
    if choice == "cc":
        ctx.await_text(project.id, "cc_address")
        return [screen(ASK_CC)]
    if choice == "clear":
        project = data.set_recipients(ctx.conn, project.id, project.to, [])
        return [recipients_screen(project)]
    if choice == "find":
        return await find_contacts(ctx, project, None)
    if choice == "focus":
        ctx.await_text(project.id, "contact_focus")
        return [screen(ASK_FOCUS)]
    if choice == "add":
        ctx.await_text(project.id, "add_contact")
        return [screen(ASK_CONTACT)]
    if choice == "show":
        return [recipients_screen(project)]
    if choice == "go":
        if not project.to:  # FR-CON-02
            return [screen(NEED_TO), recipients_screen(project)]
        return [await outreach_draft(ctx, project)]
    return [screen(s.STALE)]


async def on_address_text(ctx: Ctx, project: Project, text: str, field: str) -> list[Screen]:
    """Change To / Add CC: every address must be in email format (FR-CON-02)."""
    addresses = data.split_addresses(text)
    bad = [a for a in addresses if not data.is_email(a)]
    if not addresses or bad:
        what = ", ".join(bad) if bad else "That"
        ctx.await_text(project.id, field)
        return [screen(f"{what} is not an email address. Type the address again.")]
    if field == "to_address":
        project = data.set_recipients(ctx.conn, project.id, addresses, project.cc)
    else:
        project = data.set_recipients(ctx.conn, project.id, project.to, [*project.cc, *addresses])
    ctx.open(project.id)
    return [recipients_screen(project)]


async def find_contacts(ctx: Ctx, project: Project, focus: str | None) -> list[Screen]:
    """FR-CON-03, 04: publicly listed people with source and LinkedIn links. The email
    is shown only when it was published, with its source (FR-CON-06)."""
    result = await ctx.agents.find_contacts(
        project.id,
        project.company,
        focus,
        _content(ctx, project, "profile"),
        ranked_portfolios(ctx, project),
        [c.name for c in data.list_contacts(ctx.conn, project.id)],
    )
    lines = [f"Contacts at {project.company}. {result.get('search_summary', '')}".strip()]
    rows = []
    for i, c in enumerate(result.get("contacts", []), start=1):
        published = c.get("public_email") if c.get("email_source_url") else None
        saved = data.add_contact(
            ctx.conn,
            project.id,
            c["name"],
            c.get("role"),
            published,
            c.get("linkedin_url"),
            c.get("source_url", ""),
        )
        lines.append(f"\n{i}. {saved.name}: {saved.role or '[role not sure]'}")
        if c.get("reason"):
            lines.append(f"   Why: {c['reason']}")
        lines.append(f"   Source: {saved.source_url}")
        lines.append(f"   LinkedIn: {saved.linkedin_url or '(not found)'}")
        if saved.email:
            lines.append(f"   Email: {saved.email} (published: {c['email_source_url']})")
            rows.append(
                [
                    btn(f"To: {s.short(saved.name, 20)}", s.CONTACT, project.id, saved.id, "to"),
                    btn(f"CC: {s.short(saved.name, 20)}", s.CONTACT, project.id, saved.id, "cc"),
                ]
            )
        else:
            lines.append("   Email: (not published; type it with Change To if you find it)")
    if not result.get("contacts"):
        lines.append("\nNo one found. Try Other roles.")
    if result.get("note"):
        lines.append(f"\nNote: {result['note']}")
    rows.append([btn(s.OTHER_ROLES, s.RECIPIENTS, project.id, "focus")])
    rows.append([btn(s.BACK_TO_RECIPIENTS, s.RECIPIENTS, project.id, "show")])
    ctx.open(project.id)
    return [screen("\n".join(lines), *rows)]


async def on_focus_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    if len(text) > MAX_COMMENT:
        return [screen(TOO_LONG)]
    return await find_contacts(ctx, project, text)  # FR-CON-04


def parse_contact(text: str) -> dict | None:
    """"name, role, email, LinkedIn" in any order after the name; None without name+email."""
    parts = [" ".join(p.split()) for p in text.split(",") if p.strip()]
    if len(parts) < 2:
        return None
    name, rest = parts[0], parts[1:]
    emails = [p for p in rest if data.is_email(p)]
    links = [p for p in rest if p.lower().startswith(("http://", "https://", "www.", "linkedin."))]
    roles = [p for p in rest if p not in emails and p not in links]
    if data.is_email(name) or len(emails) != 1:
        return None
    link = links[0] if links else None
    if link and not link.lower().startswith("http"):
        link = f"https://{link}"
    return {"name": name, "role": ", ".join(roles) or None, "email": emails[0], "linkedin": link}


async def on_add_contact_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    """FR-CON-05: a contact the user adds; then set it as To or CC."""
    if len(text) > MAX_COMMENT:
        return [screen(TOO_LONG)]
    given = parse_contact(text)
    if given is None:
        return [screen(CONTACT_NEEDS)]  # still waiting
    saved = data.add_contact(
        ctx.conn,
        project.id,
        given["name"],
        given["role"],
        given["email"],
        given["linkedin"],
        f"added by {ctx.user_name}",
    )
    lines = [f"Contact saved: {saved.name}, {saved.role or '[role not given]'}, {saved.email}"]
    if saved.linkedin_url:
        lines.append(f"LinkedIn: {saved.linkedin_url}")
    elif given["linkedin"]:
        lines.append("The LinkedIn link was left out: only profile links (linkedin.com/in/...) are kept.")
    lines.append("Set this contact as To or CC.")
    ctx.open(project.id)
    return [
        screen(
            "\n".join(lines),
            [
                btn(f"To: {s.short(saved.name, 20)}", s.CONTACT, project.id, saved.id, "to"),
                btn(f"CC: {s.short(saved.name, 20)}", s.CONTACT, project.id, saved.id, "cc"),
            ],
            [btn(s.BACK_TO_RECIPIENTS, s.RECIPIENTS, project.id, "show")],
        )
    ]


async def on_contact(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Set a found contact as To, or add as CC (FR-CON-05)."""
    try:
        contact = data.get_contact(ctx.conn, int(args[0]))
        choice = args[1]
    except (IndexError, ValueError):
        return [screen(s.STALE)]
    if contact is None or contact.project_id != project.id or not contact.email:
        return [screen(s.STALE)]
    if choice == "to":
        project = data.set_recipients(ctx.conn, project.id, [contact.email], project.cc)
    else:
        project = data.set_recipients(
            ctx.conn, project.id, project.to, [*project.cc, contact.email]
        )
    return [recipients_screen(project)]


def _to_name(ctx: Ctx, project: Project) -> str | None:
    """FR-EML-02: the saved contact whose address is the first To."""
    if not project.to:
        return None
    for c in data.list_contacts(ctx.conn, project.id):
        if c.email and c.email.lower() == project.to[0].lower():
            return c.name
    return None


def email_screen(project: Project, draft: Email, intro: str = "") -> Screen:
    """FR-EML-03: To and CC above the subject on every draft."""
    text = (
        f"Stage 5: Email draft (version {draft.version})\n"
        f"To: {', '.join(project.to) or '(none)'}\n"
        f"CC: {', '.join(project.cc) or '(none)'}\n"
        f"Subject: {draft.subject}\n\n{draft.body}\n{s.SIGNOFF_NOTE}"
    ) + s.club_facts(draft.based_on.get("club_sources"), "email")  # FR-KB-02
    if draft.version > 1:
        text += "\n\n(Earlier versions are kept.)"
    return screen(
        _with_intro(intro, text),
        [btn(s.APPROVE_SEND, s.SEND, project.id, draft.id)],
        [
            btn(s.REFINE, s.REFINE_EMAIL, project.id, draft.id),
            btn(s.EDIT_RECIPIENTS, s.RECIPIENTS, project.id, "show"),  # FR-EML-05
        ],
        _nav_row(project),
    )


def show_draft(ctx: Ctx, project: Project, draft: Email, intro: str = "") -> Screen:
    """Show a draft (outreach or follow-up) and record the To/CC it was shown with."""
    from orchestrator import sending

    draft = data.set_draft_recipients(ctx.conn, draft.id, project.to, project.cc)
    if draft.kind == "outreach":
        return email_screen(project, draft, intro)
    return sending.followup_screen(project, draft, intro)


def with_sources(based_on: dict, made: dict) -> dict:
    """What a draft was made from, with the source file of each club fact (FR-KB-02)."""
    return {**based_on, "club_sources": made.get("club_sources", [])}


async def outreach_draft(ctx: Ctx, project: Project, intro: str = "") -> Screen:
    """The latest unsent draft if it was made from the current brief and To; otherwise a
    new version (FR-EML-01, FR-NAV-02/03)."""
    brief = data.latest_output(ctx.conn, project.id, "brief")
    to_name = _to_name(ctx, project)
    want = {"brief": brief.version if brief else None, "to_name": to_name}
    draft = data.latest_email(ctx.conn, project.id, "outreach", "draft")
    if draft is None or any(draft.based_on.get(k) != v for k, v in want.items()):
        profile = data.latest_output(ctx.conn, project.id, "profile")
        made = await ctx.agents.write_outreach(
            project.id,
            profile.content if profile else {},
            brief.content if brief else {},
            project.portfolios,
            to_name,
            project.cc,
            _content(ctx, project, "ranking"),
        )
        draft = data.create_email(
            ctx.conn, project.id, "outreach", made["subject"], made["body"], with_sources(want, made)
        )
    ctx.open(project.id)
    return show_draft(ctx, project, draft, intro)


def draft_or_stale(ctx: Ctx, project: Project, email_id: str) -> Email | None:
    """The email if it is the project's latest unsent draft of its kind, else None."""
    try:
        email = data.get_email(ctx.conn, int(email_id))
    except ValueError:
        return None
    if email is None or email.project_id != project.id or email.status != "draft":
        return None
    latest = data.latest_email(ctx.conn, project.id, email.kind)
    return email if latest is not None and latest.id == email.id else None


async def on_refine(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    email = draft_or_stale(ctx, project, args[0]) if args else None
    if email is None:
        return [screen(s.CLOSED)]
    ctx.await_text(project.id, "refine", {"email_id": email.id})
    return [screen(ASK_REFINE)]


async def on_refine_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    """FR-EML-04: a new version from the comment; every version is kept."""
    if len(text) > MAX_COMMENT:
        return [screen(TOO_LONG)]
    email = draft_or_stale(ctx, project, str(ctx.pending.get("email_id", "")))
    if email is None:
        ctx.open(project.id)
        return [screen(s.CLOSED)]
    made = await ctx.agents.revise_email(
        project.id,
        {
            "subject": email.subject,
            "body": email.body,
            "club_sources": email.based_on.get("club_sources", []),
        },
        text,
    )
    new = data.create_email(
        ctx.conn,
        project.id,
        email.kind,
        email.subject if email.kind != "outreach" else made["subject"],
        made["body"],
        with_sources({**email.based_on, "comment": text}, made),
    )
    ctx.open(project.id)
    return [show_draft(ctx, project, new)]


# --- Stage 6: Pitch deck ---

_SLIDE = re.compile(r"slides?\s*((?:\d+\s*(?:,|and|&|-)?\s*)+)", re.IGNORECASE)


def named_slides(text: str, count: int) -> list[int]:
    """Slide numbers named in the text ("Slide 4", "slides 2 and 3"), within 1..count."""
    found: set[int] = set()
    for m in _SLIDE.finditer(text):
        found.update(int(n) for n in re.findall(r"\d+", m.group(1)))
    return sorted(n for n in found if 1 <= n <= count)


SLIDE_LABELS = {
    "title": "Title",
    "about": "About MLDA",
    "points": "Portfolio, 3 points",
    "paragraphs": "Portfolio, 2 paragraphs",
    "section": "Section",
    "project_mentorship": "Past project (mentorship)",
    "project_funding": "Past project (funding)",
    "process": "4-step process",
    "timeline": "Timeline",
    "thank_you": "Thank you",
}


def slide_lines(sl: dict) -> list[str]:
    """One typed slide (runtime/schemas/deck.json) as short text lines."""
    kind = sl.get("type", "")
    head = f"Slide {sl.get('number')}: {SLIDE_LABELS.get(kind, kind)}"
    body: list[str] = []
    if kind == "title":
        head += f". {sl.get('portfolio', '')} x {sl.get('company', '')}"
        body.append(sl.get("value_proposition", ""))
    elif kind in ("points", "paragraphs"):
        head += f". {sl.get('portfolio', '')}: {sl.get('heading', '')}"
        body.extend(sl.get(kind, []))
    elif kind == "section":
        head += f". {sl.get('title', '')}"
        body.append(sl.get("subtitle", ""))
    elif kind == "project_mentorship":
        head += f". {sl.get('project_name', '')} ({sl.get('partner', '')})"
        body += [f"Built: {sl.get('built', '')}", f"Result: {sl.get('result', '')}",
                 f"Mentorship: {sl.get('mentorship', '')}"]
    elif kind == "project_funding":
        head += f". {sl.get('title', '')}: {sl.get('project_team', '')}"
        body += [f"Built: {sl.get('built', '')}", f"Result: {sl.get('result', '')}",
                 f"Funding: {sl.get('funding', '')}"]
    elif kind in ("about", "process", "timeline"):
        if kind != "about":
            head += f". {sl.get('title', '')}"
        if kind == "timeline" and sl.get("summary_line"):
            body.append(sl["summary_line"])
        key = {"about": "points", "process": "steps", "timeline": "stages"}[kind]
        body.extend(f"{x.get('title', '')}: {x.get('text', '')}" for x in sl.get(key, []))
    elif kind == "thank_you":
        body += [f"Phone: {sl.get('phone', '')}", f"Email: {sl.get('email', '')}",
                 f"Address: {sl.get('address', '')}"]
    lines = [head] + [f"  - {b}" for b in body if b]
    if sl.get("notes"):
        lines.append(f"  Notes: {sl['notes']}")
    return lines


def deck_text(project: Project, out: StageOutput) -> str:
    """Slides, agenda and talking points (FR-PIT-01), also shown under Documents."""
    d = out.content
    lines = [f"Stage 6: Pitch deck (version {out.version}). {project.company}\n"]
    for sl in d.get("slides", []):
        lines.extend(slide_lines(sl))
    lines.append("\nAgenda:")
    lines.extend(f"  - {a['item']} ({a['minutes']} min)" for a in d.get("agenda", []))
    lines.append("\nTalking points:")
    lines.extend(f"  - {t}" for t in d.get("talking_points", []))
    if out.version > 1:
        lines.append(f"\nChanged slides: {', '.join(map(str, d.get('changed_slides', [])))}")
    if d.get("note"):
        lines.append(f"Note: {d['note']}")
    return "\n".join(lines) + s.club_facts(d.get("club_sources"), "slides")  # FR-KB-02


def deck_rows(project: Project) -> list[list]:
    return [
        [btn(s.APPROVE, s.DECK, project.id, "ok"), btn(s.EDIT, s.DECK, project.id, "edit")],
        [btn(s.DOWNLOAD_DECK, s.DECK, project.id, "pptx")],  # FR-PIT-03
        [btn(s.NOTES_PDF, s.DECK, project.id, "notes")],  # FR-PIT-06
        [btn(s.CANCEL, s.CANCEL_ACT, project.id)],
    ]


def deck_screen(project: Project, out: StageOutput, intro: str = "") -> Screen:
    return screen(_with_intro(intro, deck_text(project, out)), *deck_rows(project))


async def deck_screens(
    ctx: Ctx, project: Project, out: StageOutput, intro: str = ""
) -> list[Screen]:
    """The .pptx, then the deck text with the buttons (FR-PIT-01, FR-PIT-03)."""
    pptx = await filing.file_screen(ctx, project, out, filing.DECK_PPTX)
    return [pptx, deck_screen(project, out, intro)]


async def enter_pitch(ctx: Ctx, project: Project, intro: str = "") -> list[Screen]:
    """FR-PIT-01, FR-PIT-05: only after the outreach email is sent."""
    if not data.outreach_sent(ctx.conn, project.id):
        return [screen(s.CLOSED)]
    if project.stage == Stage.EMAIL:
        check_move(project, Stage.PITCH)
    out = data.latest_output(ctx.conn, project.id, "deck")
    if out is None or out.content.get("_portfolios") != project.portfolios:
        sent = next(
            (e for e in data.sent_emails(ctx.conn, project.id) if e.kind == "outreach"), None
        )
        deck = await ctx.agents.build_deck(
            project.id,
            _content(ctx, project, "profile"),
            _content(ctx, project, "brief"),
            ranked_portfolios(ctx, project),
            {"subject": sent.subject, "body": sent.body} if sent else None,
        )
        out = data.save_output(
            ctx.conn, project.id, "deck", {**deck, "_portfolios": project.portfolios}
        )
    if project.stage == Stage.EMAIL:
        project = move(ctx, project, Stage.PITCH)
    ctx.open(project.id)
    return await deck_screens(ctx, project, out, intro)


async def on_slides(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    """Draft slides now? Now: stage 6. Later: paused, resume from Existing (FR-EML-07)."""
    if args and args[0] == "now":
        return await enter_pitch(ctx, project)
    if args and args[0] == "later":
        ctx.open(None)
        return [screen(LATER_TEXT, [btn(s.MENU_LABEL, s.MENU, "start")])]
    return [screen(s.STALE)]


async def on_deck(ctx: Ctx, project: Project, args: list[str]) -> list[Screen]:
    out = data.latest_output(ctx.conn, project.id, "deck")
    if out is None:
        return await enter_pitch(ctx, project)
    if args and args[0] in ("pptx", "notes"):  # the buttons come back with the file
        kind = filing.DECK_PPTX if args[0] == "pptx" else filing.NOTES_PDF
        return [await filing.file_screen(ctx, project, out, kind, *deck_rows(project))]
    if args and args[0] == "ok":  # FR-PIT-04: saved; the project stays open for tracking
        project = move(ctx, project, Stage.DECK_READY)
        ctx.open(project.id)
        return [
            screen(
                f"Deck version {out.version} saved. The project stays open for reply tracking. "
                "Its files are under /start > Existing outreach project > Documents.",
                [btn(s.MENU_LABEL, s.MENU, "start")],
            )
        ]
    if args and args[0] == "edit":
        ctx.await_text(project.id, "deck_edit")
        return [screen(ASK_DECK_EDIT)]
    return [screen(s.STALE)]


def merged_sources(old: dict, made: dict) -> list[dict]:
    """FR-KB-02: slides that were not edited keep their sources, so both lists count."""
    both = [*(old.get("club_sources") or []), *(made.get("club_sources") or [])]
    return [c for i, c in enumerate(both) if c not in both[:i]]


async def on_deck_edit_text(ctx: Ctx, project: Project, text: str) -> list[Screen]:
    """FR-PIT-02: change only the named slides; the others are kept as they were."""
    if len(text) > MAX_COMMENT:
        return [screen(TOO_LONG)]
    out = data.latest_output(ctx.conn, project.id, "deck")
    if out is None:
        ctx.open(project.id)
        return [screen(s.CLOSED)]
    old = out.content
    numbers = named_slides(text, len(old.get("slides", [])))
    if not numbers:
        return [screen(NAME_SLIDES)]  # still waiting
    made = await ctx.agents.edit_deck(project.id, old, text, numbers)
    new_by_number = {sl["number"]: sl for sl in made.get("slides", [])}
    slides = [
        new_by_number.get(sl["number"], sl) if sl["number"] in numbers else sl
        for sl in old["slides"]
    ]
    saved = data.save_output(
        ctx.conn,
        project.id,
        "deck",
        {
            **old,
            **made,
            "slides": slides,
            "changed_slides": numbers,
            "club_sources": merged_sources(old, made),
            "_portfolios": old.get("_portfolios"),
        },
    )
    ctx.open(project.id)
    return await deck_screens(ctx, project, saved)
