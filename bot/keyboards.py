"""Inline button builders. Every keyboard in the bot is built here.

Callback data format: "<action>[:<arg>...]", e.g. "menu:new" or "sel:12:3".
Only short IDs and codes go in it (never company names or free text); handlers
look things up by ID. Telegram allows at most 64 bytes.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# Button labels and actions live in orchestrator/screens.py (wording from the workflow doc).
from orchestrator.screens import (
    ACCOUNT,
    APPROVE,
    APPROVE_SEND,
    BACK,
    CANCEL,
    CHOOSE_ANOTHER,
    CONTINUE,
    DISCONNECT,
    EXISTING_PROJECT,
    MENU,
    NEW_PROJECT,
    PROCEED_ANYWAY,
    RECONNECT,
    REFINE,
    REOPEN,
    SEARCH_AGAIN,
    UNDERSTAND,
    Screen,
)

__all__ = [
    "ACCOUNT",
    "APPROVE",
    "APPROVE_SEND",
    "BACK",
    "CANCEL",
    "CHOOSE_ANOTHER",
    "CONTINUE",
    "DISCONNECT",
    "EXISTING_PROJECT",
    "MENU",
    "NEW_PROJECT",
    "PROCEED_ANYWAY",
    "RECONNECT",
    "REFINE",
    "REOPEN",
    "SEARCH_AGAIN",
    "UNDERSTAND",
]

MAX_CALLBACK_BYTES = 64
_PART = re.compile(r"^[A-Za-z0-9_-]+$")


def callback_data(action: str, *args: str | int) -> str:
    """Build callback data; raise ValueError if a part is unsafe or it is too long."""
    parts = [action, *(str(a) for a in args)]
    for part in parts:
        if not _PART.match(part):
            raise ValueError(f"callback part must be letters, digits, _ or -: {part!r}")
    data = ":".join(parts)
    if len(data.encode()) > MAX_CALLBACK_BYTES:
        raise ValueError(f"callback data longer than {MAX_CALLBACK_BYTES} bytes")
    return data


def parse_callback(data: str | None) -> tuple[str, list[str]]:
    """Split callback data into (action, args). Empty or missing data gives ("", [])."""
    if not data:
        return "", []
    action, *args = data.split(":")
    return action, args


def button(label: str, action: str, *args: str | int) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, callback_data=callback_data(action, *args))


def keyboard(rows: Sequence[Sequence[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    """One inner list per row of buttons."""
    return InlineKeyboardMarkup([list(row) for row in rows])


def start_menu() -> InlineKeyboardMarkup:
    """New and Existing outreach project, one per row (FR-MENU-01)."""
    return keyboard(
        [
            [button(NEW_PROJECT, MENU, "new")],
            [button(EXISTING_PROJECT, MENU, "existing")],
        ]
    )


def account_buttons(connected: bool) -> InlineKeyboardMarkup:
    """/account: Reconnect, plus Disconnect while connected (FR-GML-03)."""
    row = [button(RECONNECT, ACCOUNT, "reconnect")]
    if connected:
        row.append(button(DISCONNECT, ACCOUNT, "disconnect"))
    return keyboard([row])


def reconnect_button() -> InlineKeyboardMarkup:
    """FR-GML-04: the button on the login-rejected message."""
    return keyboard([[button(RECONNECT, ACCOUNT, "reconnect")]])


def markup(screen: Screen) -> InlineKeyboardMarkup | None:
    """The screen's buttons as an inline keyboard (None when it has none)."""
    if not screen.buttons:
        return None
    return keyboard([[button(b.label, b.action, *b.args) for b in row] for row in screen.buttons])
