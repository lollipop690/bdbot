"""Stage moves (Data requirements: stage state; FR-NAV-01, 04, 05)."""

from __future__ import annotations

import pytest

from orchestrator.stages import BACK_TARGETS, Stage, back_targets, can_move

FORWARD = [
    (Stage.DRAFT, Stage.FIND),
    (Stage.DRAFT, Stage.RESEARCH),
    (Stage.FIND, Stage.RESEARCH),
    (Stage.RESEARCH, Stage.MATCH),
    (Stage.MATCH, Stage.BRIEF),
    (Stage.BRIEF, Stage.EMAIL),
    (Stage.EMAIL, Stage.PITCH),
    (Stage.PITCH, Stage.DECK_READY),
]


@pytest.mark.parametrize(("a", "b"), FORWARD)
def test_forward_moves(a, b):
    assert can_move(a, b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (Stage.DRAFT, Stage.MATCH),
        (Stage.RESEARCH, Stage.BRIEF),
        (Stage.BRIEF, Stage.PITCH),
        (Stage.DECK_READY, Stage.FIND),
        (Stage.PITCH, Stage.BRIEF),  # email sent: earlier stages locked (FR-NAV-01)
    ],
)
def test_skips_and_locked_moves_refused(a, b):
    assert not can_move(a, b)


def test_back_targets__FR_NAV_01():
    assert back_targets(Stage.FIND) == []
    assert back_targets(Stage.RESEARCH) == [Stage.FIND]
    assert back_targets(Stage.EMAIL) == list(BACK_TARGETS)
    assert back_targets(Stage.PITCH) == []
    assert back_targets(Stage.CANCELLED) == []
    for target in BACK_TARGETS[:3]:
        assert can_move(Stage.BRIEF, target)


@pytest.mark.parametrize("stage", [s for s in Stage if s != Stage.CANCELLED])
def test_cancel_from_every_stage__FR_NAV_04(stage):
    assert can_move(stage, Stage.CANCELLED)


def test_reopen_only_to_saved_stage__FR_NAV_05():
    assert can_move(Stage.CANCELLED, Stage.MATCH, cancelled_at=Stage.MATCH)
    assert not can_move(Stage.CANCELLED, Stage.EMAIL, cancelled_at=Stage.MATCH)
    assert not can_move(Stage.CANCELLED, Stage.MATCH)
