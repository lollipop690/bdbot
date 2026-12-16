"""Stages, thread states and project statuses (Data requirements and state rules).

Stage: draft -> find -> research -> match -> brief -> email -> pitch -> deck_ready;
any stage -> cancelled; Reopen returns to the saved stage. Moves between stages
are added with the orchestrator (Stage 5).
"""

from __future__ import annotations

from enum import StrEnum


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
