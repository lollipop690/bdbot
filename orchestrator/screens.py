"""What the bot shows: plain text plus buttons, built by the orchestrator.

The orchestrator returns Screen objects; bot/keyboards.py turns the buttons into
Telegram inline keyboards. Text is plain (no HTML), so company and web text needs
no escaping. Labels match the workflow doc (docs/BDBot_v4.1_MVP_workflow.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SGT = timezone(timedelta(hours=8), "SGT")  # NFR-LOC-01: Singapore time, no daylight saving

# --- Button labels ---
NEW_PROJECT = "New outreach project"  # FR-MENU-01
EXISTING_PROJECT = "Existing outreach project"  # FR-MENU-01
FIND_ONE = "Find a company"  # FR-MENU-03
HAVE_ONE = "I have a company"  # FR-MENU-03
SELECT = "Select"
SEARCH_AGAIN = "Search again"
SAME_CRITERIA = "Same criteria"  # FR-FIND-03
NEW_CRITERIA = "New criteria"
PROCEED_ANYWAY = "Proceed anyway"
CHOOSE_ANOTHER = "Choose another"
CONTINUE = "Continue"
APPROVE = "Approve"
EDIT = "Edit"
DONE = "Done"
UNDERSTAND = "Understand"
CHANGE_TO = "Change To"  # FR-CON-01
ADD_CC = "Add CC"
CLEAR_CC = "Clear CC"
FIND_CONTACTS = "Find contacts"
ADD_CONTACT = "Add contact"  # FR-CON-05
SIGNOFF_NOTE = "(Your sign-off with the MLDA logo is added when it is sent.)"  # FR-GML-09
OTHER_ROLES = "Other roles"  # FR-CON-04
BACK_TO_RECIPIENTS = "Back to recipients"
EDIT_RECIPIENTS = "Edit To / CC"  # FR-EML-05
REFINE = "Refine"
APPROVE_SEND = "Approve & Send"
NOW = "Now"
LATER = "Later"
BACK = "Back"
CANCEL = "Cancel"
RETRY = "Retry"
CANCEL_SUGGESTED = "Cancel project (suggested)"
REOPEN = "Reopen"
RESUME = "Resume"
SEND_FOLLOW_UP = "Send follow-up"  # FR-MENU-05
REMINDER = "Reminder"  # FR-FUP-03
THANK_YOU = "Thank you"
ANSWER_QUERY = "Answer a query"
DISCARD = "Discard"
REDRAFT = "Re-draft"  # FR-FUP-06
BACK_TO_MENU = "No, back to menu"
MENU_LABEL = "Menu"
DRAFT_THANK_YOU = "Draft thank-you"  # FR-FUP-04
DOCUMENTS = "Documents"  # FR-MENU-07
OLDER_VERSIONS = "Older versions"
BACK_TO_DOCUMENTS = "Back to documents"
BACK_TO_PROJECT = "Back to project"
OTHER_PROJECT = "Other project"
DOWNLOAD_DECK = "Download deck (.pptx)"  # FR-PIT-03
NOTES_PDF = "Meeting notes PDF"  # FR-PIT-06
VIEW_REPLY = "View reply"  # FR-TRK-02
ANSWER_REPLY = "Answer their query"
OPEN_PROJECT = "Open project"
REOPEN_PROJECT = "Reopen project"  # FR-TRK-04
NOT_RELATED = "Not related"  # FR-GML-07
ANSWER_LATEST = "Answer their latest reply"  # FR-FUP-05
SKIP = "Skip"  # FR-FUP-01: the bot's own reminder draft
RECONNECT = "Reconnect"  # FR-GML-03, FR-GML-04
DISCONNECT = "Disconnect"  # FR-GML-03

# --- Callback actions (short: Telegram allows 64 bytes of callback data) ---
MENU = "menu"  # new, existing, start
ACCOUNT = "acct"  # handled in bot/handlers/account.py
HOW = "how"  # <pid> find|have
PICK = "pick"  # <pid> <round version> <index>
AGAIN = "again"  # <pid> [same|new]
DUP = "dup"  # <pid> go|other
NEXT = "next"  # <pid> <stage>: Continue (research), Understand (brief)
APPROVE_PF = "appr"  # <pid>
EDIT_PF = "edpf"  # <pid>
TOGGLE_PF = "tog"  # <pid> <portfolio index>
DONE_PF = "dnpf"  # <pid>
RECIPIENTS = "rcp"  # <pid> to|cc|clear|find|focus|show|go
CONTACT = "ct"  # <pid> <contact id> to|cc
SEND = "send"  # <pid> <email id>
REFINE_EMAIL = "ref"  # <pid> <email id>
SLIDES = "slides"  # <pid> now|later
DECK = "deck"  # <pid> ok|edit|pptx|notes
BACK_ACT = "back"  # <pid>
BACK_TO = "bk"  # <pid> <stage>
CANCEL_ACT = "cancel"  # <pid>
REOPEN_ACT = "reopen"  # <pid>
RESUME_ACT = "resume"  # <pid>
OPEN = "open"  # <pid>
FOLLOW_UP = "fu"  # <pid>
FOLLOW_UP_KIND = "fut"  # <pid> reminder|thank_you|answer
DISCARD_ACT = "fdis"  # <pid> <email id>
REDRAFT_ACT = "fre"  # <pid> <email id>
STATUS_SET = "st"  # <pid> <status>
STATUS_PICK = "stp"  # <pid>
STATUS_LIST = "stl"
DOCS = "docs"  # <pid>
DOC = "doc"  # <pid> <kind> [version]
DOC_VERSIONS = "docv"  # <pid> <kind>
REPLY_VIEW = "rv"  # <pid> <reply id>
REPLY_ANSWER = "ra"  # <pid>
REPLY_UNLINK = "rn"  # <pid> <reply id>


@dataclass(frozen=True)
class Btn:
    label: str
    action: str
    args: tuple[str | int, ...] = ()


def btn(label: str, action: str, *args: str | int) -> Btn:
    return Btn(label, action, args)


@dataclass(frozen=True)
class Screen:
    """One message. edit=True: replace the pressed message instead of sending a new one.
    document: a file to send, with the text as its caption."""

    text: str
    buttons: tuple[tuple[Btn, ...], ...] = ()
    edit: bool = False
    document: Path | None = None


def screen(
    text: str,
    *rows: list[Btn] | tuple[Btn, ...],
    edit: bool = False,
    document: Path | None = None,
) -> Screen:
    return Screen(text, tuple(tuple(r) for r in rows if r), edit, document)


# --- Common texts ---
NEXT_STEP = "Send /start to open the menu."
START_TEXT = "New or existing project?"  # workflow doc wording
STALE = f"This button no longer works. {NEXT_STEP}"
CLOSED = f"This step is closed: the project has moved on. {NEXT_STEP}"
TEXT_HINT = f"I am not waiting for any text right now. {NEXT_STEP}"
NO_OPEN = "No project is open. Send /start and open one with Existing outreach project."
ASK_PROJECT_NAME = "Type a name for the new project."
FIX_STEPS = (
    "To fix it:\n"
    "1. Create a new app password at https://myaccount.google.com/apppasswords\n"
    "2. Put it in .env as GMAIL_APP_PASSWORD\n"
    "3. Run: docker compose up -d\n"
)
RECONNECT_NOTICE = (
    "Gmail rejected the app password, so sending and reply checks are paused. "
    "Your drafts are kept.\n" + FIX_STEPS + "4. Press Reconnect."
)  # FR-GML-04


def start_screen() -> Screen:
    """FR-MENU-01."""
    return screen(
        START_TEXT,
        [btn(NEW_PROJECT, MENU, "new")],
        [btn(EXISTING_PROJECT, MENU, "existing")],
    )


def reconnect_screen() -> Screen:
    return screen(RECONNECT_NOTICE, [btn(RECONNECT, ACCOUNT, "reconnect")])


def when(iso: str | None) -> str:
    """UTC ISO time as Singapore time, DD MMM YYYY, HH:MM (NFR-LOC-01)."""
    if not iso:
        return ""
    try:
        return datetime.fromisoformat(iso).astimezone(SGT).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return iso


def day(iso: str) -> str:
    """UTC ISO time as a Singapore date, DD MMM YYYY (NFR-LOC-01)."""
    return when(iso).split(",")[0]


def short(text: str, limit: int = 40) -> str:
    """Trim a label so buttons stay readable on a phone."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def items(values: list | None) -> str:
    """A list as "a, b, c"; empty shows [not sure] (FR-RES-01)."""
    values = [str(v) for v in values or [] if str(v).strip()]
    return ", ".join(values) if values else "[not sure]"


def or_not_sure(value: str | None) -> str:
    return value if value and value.strip() else "[not sure]"


def club_facts(sources: list[dict] | None, where: str) -> str:
    """The club facts used with their source file (FR-KB-02), for Keane only; "" if none."""
    if not sources:
        return ""
    lines = [f"  - {c.get('fact', '')} [{c.get('file', '')}]" for c in sources]
    return f"\n\nClub facts used (not in the {where}):\n" + "\n".join(lines)
