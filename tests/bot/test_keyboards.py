"""Inline button helpers."""

import pytest

from bot import keyboards as kb


def test_callback_data_round_trip():
    data = kb.callback_data("sel", 12, "3")
    assert data == "sel:12:3"
    assert kb.parse_callback(data) == ("sel", ["12", "3"])


def test_parse_empty_callback():
    assert kb.parse_callback(None) == ("", [])
    assert kb.parse_callback("") == ("", [])


@pytest.mark.parametrize("bad", ["a:b", "Acme Pte Ltd", "", "é"])
def test_callback_rejects_unsafe_parts(bad):
    with pytest.raises(ValueError):
        kb.callback_data("sel", bad)


def test_callback_rejects_over_64_bytes():
    kb.callback_data("x" * 64)  # exactly 64 is fine
    with pytest.raises(ValueError):
        kb.callback_data("x" * 65)


def test_start_menu_buttons__FR_MENU_01():
    rows = kb.start_menu().inline_keyboard
    labels = [[b.text for b in row] for row in rows]
    assert labels == [["New outreach project"], ["Existing outreach project"]]
    assert [row[0].callback_data for row in rows] == ["menu:new", "menu:existing"]


def test_keyboard_rows():
    markup = kb.keyboard([[kb.button(kb.BACK, "back", 1), kb.button(kb.CANCEL, "cancel", 1)]])
    assert [b.text for b in markup.inline_keyboard[0]] == ["Back", "Cancel"]
