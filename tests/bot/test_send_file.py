"""Files in Telegram: sent as a document, and a clear message when that fails."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from telegram.error import TimedOut

from bot.handlers.common import MAX_CAPTION, send_screens
from orchestrator.screens import btn, screen


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "acme_brief_v1.pdf"
    path.write_bytes(b"%PDF")
    return path


async def test_document_with_caption_and_buttons__FR_BRF_02(context, pdf):
    context.bot.send_document = AsyncMock()
    scr = screen("x" * 3000, [btn("Approve", "deck", 1, "ok")], document=pdf)
    await send_screens(context, 111, [scr, screen("next")])
    sent = context.bot.send_document.call_args.kwargs
    assert sent["chat_id"] == 111 and sent["filename"] == "acme_brief_v1.pdf"
    assert len(sent["caption"]) == MAX_CAPTION
    assert sent["reply_markup"].inline_keyboard[0][0].text == "Approve"
    assert context.bot.send_message.call_args.kwargs["text"] == "next"


@pytest.mark.parametrize("gone", [False, True])
async def test_failed_upload_says_so_and_goes_on__FR_BRF_02(context, pdf, gone):
    context.bot.send_document = AsyncMock(side_effect=TimedOut())
    if gone:
        pdf.unlink()
    scr = screen("Brief", [btn("Approve", "deck", 1, "ok")], document=pdf)
    await send_screens(context, 111, [scr, screen("next")])
    first, second = context.bot.send_message.call_args_list
    assert "sending it in Telegram failed" in first.kwargs["text"] and "Documents" in first.kwargs["text"]
    assert first.kwargs["reply_markup"] is not None and second.kwargs["text"] == "next"
