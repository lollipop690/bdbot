"""Stages, thread states and project statuses (Data requirements and state rules).

Stage: draft -> find -> research -> match -> brief -> email -> pitch -> deck_ready;
any stage -> cancelled; Reopen returns to the saved stage. Back moves to any earlier
stage among 1-4 until the outreach email is sent (FR-NAV-01).
"""

from __future__ import annotations

from enum import StrEnum

from tools import data


class Stage(StrEnum):
    DRAFT = "draft"
    FIND = "find"  # stage 1
    RESEARCH = "research"  # stage 2
    MATCH = "match"  # stage 3
    BRIEF = "brief"  # stage 4
    EMAIL = "email"  # stage 5
    PITCH = "pitch"  # stage 6
    DECK_READY = "deck_ready"
    CANCELLED = "cancelled"


STAGE_LABELS = {
    Stage.DRAFT: "New (no company yet)",
    Stage.FIND: "1 Find",
    Stage.RESEARCH: "2 Research",
    Stage.MATCH: "3 Match",
    Stage.BRIEF: "4 Brief",
    Stage.EMAIL: "5 Email",
    Stage.PITCH: "6 Pitch",
    Stage.DECK_READY: "Deck ready",
    Stage.CANCELLED: "Cancelled",
}


class ThreadState(StrEnum):
    """Set by the bot only (FR-TRK-03)."""

    NONE = "none"
    AWAITING_REPLY = "awaiting_reply"
    REPLIED = "replied"


THREAD_LABELS = {
    ThreadState.NONE: "no email yet",
    ThreadState.AWAITING_REPLY: "awaiting reply",
    ThreadState.REPLIED: "replied",
}


class Status(StrEnum):
    """Set only by /update_status (FR-STS-01)."""

    NONE = "none"
    MEETING_SET = "meeting_set"
    MEETING_DONE = "meeting_done"
    PARTNERED = "partnered"
    DECLINED = "declined"


STATUS_LABELS = {
    Status.NONE: "none",
    Status.MEETING_SET: "meeting set",
    Status.MEETING_DONE: "meeting done",
    Status.PARTNERED: "partnered",
    Status.DECLINED: "declined",
}


# The 4 club portfolios (FR-MAT-01), in the order shown when scores tie.
PORTFOLIOS = data.PORTFOLIOS
MIN_FIT = 50  # FR-MAT-05: below this for every portfolio -> "No suitable portfolio"

STAGE_NUMBER = {
    Stage.FIND: 1,
    Stage.RESEARCH: 2,
    Stage.MATCH: 3,
    Stage.BRIEF: 4,
    Stage.EMAIL: 5,
    Stage.PITCH: 6,
}

# Stages Back can return to (FR-NAV-01), and the stages that offer Back.
BACK_TARGETS = (Stage.FIND, Stage.RESEARCH, Stage.MATCH, Stage.BRIEF)
BACK_FROM = (Stage.RESEARCH, Stage.MATCH, Stage.BRIEF, Stage.EMAIL)

# Allowed moves (Data requirements: stage state). Cancel is allowed from every stage;
# Reopen (cancelled -> saved stage) is checked separately.
_FORWARD = {
    Stage.DRAFT: {Stage.FIND, Stage.RESEARCH},  # Find a company / I have a company
    Stage.FIND: {Stage.RESEARCH},
    Stage.RESEARCH: {Stage.MATCH},
    Stage.MATCH: {Stage.BRIEF},
    Stage.BRIEF: {Stage.EMAIL},
    Stage.EMAIL: {Stage.PITCH},  # only by sending the outreach email
    Stage.PITCH: {Stage.DECK_READY},
    Stage.DECK_READY: set(),
    Stage.CANCELLED: set(),
}


def back_targets(stage: str) -> list[Stage]:
    """Earlier stages among 1-4 that Back can go to from `stage` (empty: no Back)."""
    if stage not in BACK_FROM:
        return []
    return [s for s in BACK_TARGETS if STAGE_NUMBER[s] < STAGE_NUMBER[Stage(stage)]]


def can_move(current: str, target: str, cancelled_at: str | None = None) -> bool:
    """True if a project at `current` may move to `target`."""
    current, target = Stage(current), Stage(target)
    if current == Stage.CANCELLED:
        return cancelled_at is not None and target == Stage(cancelled_at)  # FR-NAV-05
    if target == Stage.CANCELLED:
        return True  # FR-NAV-04
    if current == target:
        return True
    return target in _FORWARD[current] or target in back_targets(current)
