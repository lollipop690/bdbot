"""Contact Finder: publicly listed people with source and LinkedIn links (FR-CON-03,
04, 06, NFR-PRIV-01, 03). Emails are kept only when published with a source page;
the code drops anything else, whatever the agent returned."""

from __future__ import annotations

import re
from collections.abc import Iterable

from agents.base import AgentRunner

TASK = "find_contacts"
STAGE = "email"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LINKEDIN = re.compile(r"^https://([a-z]{2,3}\.)?linkedin\.com/in/[^/\s?#]+/?$", re.IGNORECASE)
_URL = re.compile(r"^https?://\S+$")


def clean_contact(c: dict) -> dict | None:
    """The contact with only allowed fields, or None if it has no public source."""
    source = (c.get("source_url") or "").strip()
    if not c.get("name", "").strip() or not _URL.match(source):
        return None  # NFR-PRIV-01: no page, no contact
    email = (c.get("public_email") or "").strip()
    email_src = (c.get("email_source_url") or "").strip()
    if not (email and _EMAIL.match(email) and _URL.match(email_src)):
        email, email_src = None, None  # FR-CON-06: never a guessed email
    linkedin = (c.get("linkedin_url") or "").strip()
    return {
        **c,
        "source_url": source,
        "public_email": email,
        "email_source_url": email_src,
        "linkedin_url": linkedin if _LINKEDIN.match(linkedin) else None,
    }


async def find_contacts(
    runner: AgentRunner,
    project_id: int,
    company: str,
    focus: str | None,
    profile: dict | None = None,
    portfolios: Iterable[str] = (),
    already_found: Iterable[str] = (),
) -> dict:
    known = list(already_found)
    payload = {
        "company": company,
        "profile": profile or {},
        "selected_portfolios": list(portfolios),
        "direction": focus,  # FR-CON-04
        "already_found": known,
    }
    result = await runner.run(TASK, payload, project_id=project_id, stage=STAGE)
    seen = {n.casefold() for n in known}
    contacts = []
    for c in result.get("contacts", []):
        cleaned = clean_contact(c)
        if cleaned and cleaned["name"].casefold() not in seen:
            contacts.append(cleaned)
            seen.add(cleaned["name"].casefold())
    result["contacts"] = contacts
    return result
