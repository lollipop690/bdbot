"""Dates shown to the user: Singapore time, DD MMM YYYY (NFR-LOC-01)."""

from __future__ import annotations

from orchestrator import screens as s


def test_dates_are_singapore_time__NFR_LOC_01():
    late = "2026-12-20T17:30:00+00:00"  # already the 21st in Singapore
    assert s.day(late) == "21 Dec 2026"
    assert s.when(late) == "21 Dec 2026, 01:30"
