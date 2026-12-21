"""The new part of a reply: without the quoted earlier emails, and a short summary.

Done in code, so the 15-minute check never calls an AI (NFR-COST-01).
"""

from __future__ import annotations

import re

SUMMARY_CHARS = 300

# Where mail programs put the older emails: Gmail, Apple Mail, Outlook.
_QUOTE_START = re.compile(
    r"^(?:"
    r"On (?=[^\n]*(?:\d[:.]\d\d|@))[^\n]{5,200}(?:\n[^\n]{0,200}){0,2}?wrote:[ \t]*$"
    r"|-{2,}[ \t]*(?:Original Message|Forwarded message)[ \t]*-{2,}"
    r"|_{10,}[ \t]*\n+[ \t]*\*?From:"
    r"|\*?From:\*? [^\n]+\n\*?(?:Sent|Date|To):"
    r")",
    re.MULTILINE | re.IGNORECASE,
)


def new_text(body: str) -> str:
    """What they wrote this time. The whole text if nothing is left after cutting."""
    text = body.replace("\r\n", "\n").replace("\xa0", " ").strip()
    match = _QUOTE_START.search(text)
    kept = text[: match.start()] if match else text
    lines = [ln.rstrip() for ln in kept.split("\n") if not ln.lstrip().startswith(">")]
    short = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return short or text


def summary(text: str) -> str:
    """The first lines, for the notice; ends with "…" when there is more."""
    flat = re.sub(r"\n{2,}", "\n", text)
    if len(flat) <= SUMMARY_CHARS:
        return flat
    return flat[:SUMMARY_CHARS].rsplit(" ", 1)[0].rstrip() + "…"
