"""Cutting the quoted earlier emails out of a reply (FR-TRK-02)."""

from __future__ import annotations

import pytest

from tools.reply_text import SUMMARY_CHARS, new_text, summary

QUOTES = [
    "On Mon, 21 Dec 2026 at 09:00, MLDA <bot@example.com> wrote:\n> Old text",
    "On Mon, 21 Dec 2026 at 09:00, A Very Long Name Indeed\n<bot@example.com> wrote:\n> Old text",
    "-----Original Message-----\nFrom: MLDA\nOld text",
    "________________________________\nFrom: MLDA <bot@example.com>\nSent: Monday\nOld text",
    "From: MLDA <bot@example.com>\nSent: Monday, 21 December 2026\nTo: Jane\nOld text",
    "> Old text\n> more",
]


@pytest.mark.parametrize("quote", QUOTES)
def test_quoted_email_is_cut(quote):
    assert new_text(f"Yes please.\r\n\r\nJane\n\n{quote}") == "Yes please.\n\nJane"


def test_nothing_new_keeps_the_text():
    assert "Old text" in new_text(QUOTES[0])
    assert new_text("  \n") == ""


@pytest.mark.parametrize("text", ["On Tuesday we wrote:", "From: here to there is far."])
def test_ordinary_sentences_are_kept(text):
    assert text in new_text(f"Hi\n{text}\nBye")


def test_summary_is_short():
    text = summary("word " * 500)
    assert len(text) <= SUMMARY_CHARS + 1 and text.endswith("word…")
    assert summary("One.\n\nTwo.") == "One.\nTwo."
