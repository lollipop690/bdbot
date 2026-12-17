"""Fixed sample outputs for every production task (Stage 5: flow first, no AI).

Each method returns the same shape as its schema in runtime/schemas/, so Stage 6
replaces SampleAgents with the real agents without changing the orchestrator.
No network, no AI, no cost. Company names are made up.

To see the "No suitable portfolio" path (FR-MAT-05), pick a company whose name
contains "low" (e.g. Lowland Farms): every score is below 50%.
"""

from __future__ import annotations

import hashlib
import re

PORTFOLIOS = ("Projects", "Podcast", "Hackathons", "Learning workshops")

# (name, one-line description)
SAMPLE_COMPANIES = (
    ("Northwind Robotics", "Warehouse robots for logistics firms in Southeast Asia"),
    ("Bluefin Data", "Data platform for real-time analytics"),
    ("Kestrel AI Labs", "Computer vision models for factory inspection"),
    ("Harbourline Cloud", "GPU cloud for AI training in Singapore"),
    ("Mosaic Health Tech", "AI tools that help clinics read scans"),
    ("Lowland Farms", "Urban vertical farms (sample with a low fit)"),
    ("Tidewater Fintech", "Fraud detection for digital banks"),
    ("Orchid Speech", "Speech recognition for Singlish and regional languages"),
    ("Granite Infra", "Data centre cooling and power management"),
    ("Lumen Edge", "Edge AI chips for smart cameras"),
    ("Sagebrush Analytics", "Forecasting software for retail chains"),
    ("Quayside Mobility", "Route optimisation for ride-hailing fleets"),
    ("Pebble Learning", "Adaptive learning apps for schools"),
    ("Cobalt Security", "AI-based threat detection for SMEs"),
    ("Monsoon Climate AI", "Weather and flood risk models"),
)
ROUND_SIZE = 5  # FR-FIND-01: 5 to 10 per round


def _key(name: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", name.casefold()).split())


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _seed(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


def _first_name(name: str | None) -> str | None:
    return name.split()[0] if name else None


class SampleAgents:
    """Stand-in for the production agents. Every method is async, like the real ones."""

    provider = "sample"

    async def find_companies(
        self, project_id: int, criteria: str, exclude: list[str], previous_projects=()
    ) -> dict:
        """prospector.json. Leaves out `exclude`; never runs out (FR-FIND-05)."""
        skip = {_key(n) for n in exclude}
        found = []
        pool = [*SAMPLE_COMPANIES]
        n = 1
        while len(found) < ROUND_SIZE:
            if pool:
                name, desc = pool.pop(0)
            else:
                name, desc = f"Sample Company {n}", "Made-up company for testing more rounds"
                n += 1
            if _key(name) in skip:
                continue
            found.append(
                {
                    "name": name,
                    "website": f"https://example.com/{_slug(name)}",
                    "description": desc,
                    "fit_reason": f"Sample reason: matches '{criteria[:60]}'",
                    "source_url": f"https://example.com/{_slug(name)}/about",
                }
            )
        return {"companies": found, "note": "Sample results: no web search yet."}

    async def research_company(
        self, project_id: int, company: str, website=None, criteria=None
    ) -> dict:
        """researcher.json (FR-RES-01, 02)."""
        url = f"https://example.com/{_slug(company)}"
        return {
            "company": company,
            "industry": "Technology (sample)",
            "what_they_do": f"{company} builds software products (sample text).",
            "products": [f"{company} Platform", f"{company} API"],
            "tech": ["Python", "Kubernetes", "PyTorch"],
            "key_projects": ["Sample project: regional expansion in 2026"],
            "student_programmes": [],  # shown as [not sure]
            "sources": [{"fact": "Company overview", "url": url}],
            "check_these": ["Products and key projects are sample text"],
            "note": "Sample profile: no web research yet.",
        }

    async def match_portfolios(self, project_id: int, profile: dict) -> dict:
        """matcher.json (FR-MAT-01). Names with "low" score below 50% for every portfolio."""
        company = profile.get("company", "")
        if "low" in company.lower():
            base = [42, 35, 28, 20]
        else:
            base = [85, 70, 55, 40]
        seed = _seed(company)
        order = sorted(PORTFOLIOS, key=lambda p: _seed(f"{seed}{p}"))
        scores = [
            {"portfolio": p, "score": s, "reason": f"Sample reason for {p}."}
            for p, s in zip(order, base, strict=True)
        ]
        return {"scores": scores, "note": "Sample ranking: no AI yet."}

    async def ranking_question(
        self, project_id: int, question: str, ranking: dict, profile=None
    ) -> str:
        """FR-MAT-06: at most 3 sentences."""
        return (
            "Sample answer: the ranking is fixed sample data in this build stage. "
            "The Matcher agent will answer questions like this in Stage 6."
        )

    async def write_brief(
        self, project_id: int, profile: dict, ranking: dict, portfolios: list[str]
    ) -> dict:
        """brief.json (FR-BRF-01)."""
        company = profile.get("company", "")
        return {
            "company": company,
            "industry": profile.get("industry", "[not sure]"),
            "what_they_do": profile.get("what_they_do", "[not sure]"),
            "alignment": [
                {"portfolio": p, "how": f"Sample: how {company} fits our {p}."} for p in portfolios
            ],
            "key_projects": profile.get("key_projects", []),
            "suggested_angle": f"Sample angle: lead with {portfolios[0] if portfolios else '[portfolio]'}.",
            "sources": profile.get("sources", []),
            "club_sources": [],
            "placeholders": ["[past event results]"],
            "note": "Sample brief: no AI yet.",
        }

    async def find_contacts(
        self, project_id: int, company: str, focus: str | None, profile=None,
        portfolios=(), already_found=(),
    ) -> dict:
        """contacts.json (FR-CON-03, 04, 06). Only one person has a published address."""
        slug = _slug(company)
        roles = [focus] if focus else ["Head of Partnerships", "University Relations Lead", "CTO"]
        people = ["Alex Tan", "Priya Nair", "Daniel Lim"]
        contacts = []
        for i, role in enumerate(roles):
            name = people[i % len(people)] if not focus else f"Sam Wong ({role[:40]})"
            published = i == 0 and not focus
            contacts.append(
                {
                    "name": name,
                    "role": role,
                    "reason": f"Sample: {role} usually handles student partnerships.",
                    "source_url": f"https://example.com/{slug}/team",
                    "linkedin_url": f"https://www.linkedin.com/in/sample-{_slug(name)}",
                    "public_email": f"partnerships@{slug}.example.com" if published else None,
                    "email_source_url": f"https://example.com/{slug}/contact"
                    if published
                    else None,
                }
            )
        summary = f"Sample search for {focus}" if focus else "Sample search for partnership roles"
        return {"contacts": contacts, "search_summary": summary, "note": "Sample people."}

    async def write_outreach(
        self,
        project_id: int,
        profile: dict,
        brief: dict,
        portfolios: list[str],
        to_name: str | None,
        cc=(),
        ranking=None,
    ) -> dict:
        """email.json (FR-EML-01, 02): leads with the top portfolio; [placeholders]."""
        company = profile.get("company", "")
        greeting = _first_name(to_name) or "there"
        lead, *rest = portfolios or ["[portfolio]"]
        also = f" We would also like to explore {', '.join(rest)}." if rest else ""
        body = (
            f"Hi {greeting},\n\n"
            f"I am [your name] from MLDA @ NTU. We would love to work with {company} on "
            f"{lead}.{also}\n\n"
            "Last year our events reached [attendance] students.\n\n"
            "Would you be open to a short call in the coming weeks?\n\n"
            "Best regards,"
        )
        return {
            "subject": f"MLDA @ NTU x {company}: {lead} collaboration (sample)",
            "greeting_name": _first_name(to_name),
            "body": body,
            "club_sources": [],
            "placeholders": ["[your name]", "[attendance]"],
            "note": "Sample draft: no AI yet.",
        }

    async def revise_email(self, project_id: int, email: dict, comment: str) -> dict:
        """email.json (FR-EML-04): a new version from the user's comment."""
        return {
            "subject": email["subject"],
            "greeting_name": email.get("greeting_name"),
            "body": f"{email['body']}\n\n(Sample revision for: {comment[:200]})",
            "club_sources": [],
            "placeholders": [],
            "note": "Sample revision: no AI yet.",
        }

    async def write_reminder(
        self, project_id: int, company: str, original: dict, number: int, thread=None
    ) -> dict:
        """email.json (FR-FUP-01)."""
        return {
            "subject": original["subject"],
            "greeting_name": None,
            "body": (
                f"Hi there,\n\nI am following up on my email about working with {company} "
                f"(reminder {number}, sample).\n\nBest regards,"
            ),
            "club_sources": [],
            "placeholders": ["[your name]"],
            "note": "Sample reminder.",
        }

    async def write_thank_you(
        self, project_id: int, company: str, reason: str, thread=None
    ) -> dict:
        """email.json (FR-FUP-04)."""
        return {
            "subject": f"Thank you from MLDA @ NTU ({company})",
            "greeting_name": None,
            "body": (
                f"Hi there,\n\nThank you {reason[:300]} (sample).\n\nBest regards,"
            ),
            "club_sources": [],
            "placeholders": ["[your name]"],
            "note": "Sample thank-you.",
        }

    async def write_answer(
        self, project_id: int, company: str, question: str, thread=None
    ) -> dict:
        """email.json (FR-FUP-05)."""
        return {
            "subject": f"Re: your question ({company})",
            "greeting_name": None,
            "body": (
                f'Hi there,\n\nThanks for your question: "{question[:300]}"\n\n'
                "Sample answer: [answer].\n\nBest regards,"
            ),
            "club_sources": [],
            "placeholders": ["[answer]", "[your name]"],
            "note": "Sample answer.",
        }

    async def build_deck(
        self, project_id: int, profile: dict, brief: dict, portfolios: list[str], email_sent=None
    ) -> dict:
        """deck.json (FR-PIT-01): typed slides for the club template, agenda, talking points."""
        return sample_deck(profile.get("company", ""), portfolios)

    async def edit_deck(self, project_id: int, deck: dict, request: str, slides: list[int]) -> dict:
        """deck.json (FR-PIT-02): only the named slides change."""
        new_slides = []
        for s in deck["slides"]:
            s = dict(s)
            if s["number"] in slides:
                s["notes"] = f"{s['notes']} Sample change: {request[:200]}"
                s["summary"] = f"{s['summary']} (changed)"
            new_slides.append(s)
        return {**deck, "slides": new_slides, "changed_slides": slides}


def sample_deck(company: str, portfolios: list[str]) -> dict:
    """A deck in the shape of runtime/schemas/deck.json (typed slides)."""
    top = portfolios[0] if portfolios else "[portfolio]"
    short = (company or "[company]").upper()[:20]
    slides: list[dict] = [
        {"type": "title", "portfolio": (top if len(portfolios) < 2 else "PARTNERSHIP").upper()[:20],
         "company": short, "value_proposition": f"Working with {company} on {top} (sample)"[:70]},
        {"type": "about", "points": [
            {"title": "WHO WE ARE", "text": "[placeholder: club profile]"},
            {"title": "WHAT WE DO", "text": "[placeholder: club activities]"},
            {"title": "OUR REACH", "text": "[placeholder: member count]"},
        ]},
    ]
    for p in portfolios or ["[portfolio]"]:
        slides.append({"type": "points", "portfolio": p.upper()[:20], "heading": "THE IDEA",
                       "points": [f"What {p} is (sample)", f"What {company} gets (sample)",
                                  "What we need from you (sample)"]})
    slides += [
        {"type": "process", "title": "How it would work", "steps": [
            {"title": t, "text": "Sample step."} for t in ("Meet", "Plan", "Run", "Review")]},
        {"type": "timeline", "title": "TIMELINE", "summary_line": "From first meeting to delivery",
         "stages": [{"title": t, "text": "[placeholder: date]"}
                    for t in ("Meeting", "Scope", "Prepare", "Deliver", "Wrap up")]},
        {"type": "thank_you", "phone": "[placeholder: phone]", "email": "[placeholder: email]",
         "address": "[placeholder: address]", "year": "2027"},
    ]
    for i, s in enumerate(slides, start=1):
        s["number"] = i
        s["summary"] = f"Sample slide {i}: {s['type']}."
        s["notes"] = f"Sample talking point {i}."
    return {
        "slides": slides,
        "agenda": [
            {"item": "Introductions", "minutes": 5},
            {"item": "About MLDA @ NTU", "minutes": 5},
            {"item": "Collaboration ideas", "minutes": 15},
            {"item": "Next steps", "minutes": 5},
        ],
        "talking_points": [
            f"Lead with {top}.",
            "Ask what they want from student partnerships.",
            "Agree on a follow-up date.",
        ],
        "changed_slides": [s["number"] for s in slides],
        "club_sources": [],
        "placeholders": ["[placeholder: club profile]", "[placeholder: date]"],
        "note": "Sample deck: no AI yet.",
    }
