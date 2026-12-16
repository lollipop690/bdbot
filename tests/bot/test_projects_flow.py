"""New outreach project -> name -> saved -> /status (FR-MENU-02, FR-MENU-06)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from telegram.ext import ExtBot

from bot.handlers.callbacks import TEXT_HINT, on_button, on_text, project_saved_text
from bot.handlers.start import start_command
from bot.handlers.status import HEADER, NO_PROJECTS, project_line, split_messages, status_command
from orchestrator import flow
from tools import data

from .conftest import (
    OWNER_ID,
    make_callback_update,
    make_message_update,
    message_update,
    offline_app,
)


async def _new_project(context, name: str) -> None:
    await on_button(make_callback_update(OWNER_ID, "menu:new"), context)
    await on_text(make_message_update(OWNER_ID, name), context)


async def test_name_creates_project__FR_MENU_02(context, db):
    update = make_message_update(OWNER_ID, "AI Infra Q1")
    await on_button(make_callback_update(OWNER_ID, "menu:new"), context)
    await on_text(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(project_saved_text("AI Infra Q1"))
    [p] = data.list_projects(db)
    assert (p.name, p.owner_id, p.owner_name, p.stage) == ("AI Infra Q1", OWNER_ID, "Keane", "draft")
    state = data.get_chat_state(db, OWNER_ID)
    assert (state.project_id, state.awaiting) == (p.id, None)


async def test_same_name_twice_makes_two__FR_MENU_02(context, db):
    await _new_project(context, "AI Infra Q1")
    await _new_project(context, "AI Infra Q1")
    assert [p.name for p in data.list_projects(db)] == ["AI Infra Q1", "AI Infra Q1"]


async def test_text_after_save_is_not_a_new_project(context, db):
    await _new_project(context, "P1")
    update = make_message_update(OWNER_ID, "hello")
    await on_text(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(TEXT_HINT)
    assert len(data.list_projects(db)) == 1


async def test_start_cancels_waiting_for_name(context, db):
    await on_button(make_callback_update(OWNER_ID, "menu:new"), context)
    await start_command(make_message_update(OWNER_ID, "/start"), context)
    update = make_message_update(OWNER_ID, "hello")
    await on_text(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(TEXT_HINT)
    assert data.list_projects(db) == []


async def test_waiting_for_name_survives_restart(tmp_path):
    from storage.db import connect

    path = tmp_path / "bdbot.db"
    conn = connect(path)
    flow.begin_new_project(conn, OWNER_ID)
    conn.close()
    conn = connect(path)
    result = flow.handle_text(conn, OWNER_ID, OWNER_ID, "Keane", "After restart")
    assert result.kind == "created" and result.project.name == "After restart"


async def test_status_with_no_projects__FR_MENU_06(context):
    update = make_message_update(OWNER_ID, "/status")
    await status_command(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(NO_PROJECTS)


async def test_status_lists_stage_and_status__FR_MENU_06(context, db):
    await _new_project(context, "Older")
    await _new_project(context, "Newer")
    data.create_project(db, "Someone else's", 222, "Sam")
    update = make_message_update(OWNER_ID, "/status")
    await status_command(update, context)
    text = update.effective_message.reply_text.await_args.args[0]
    assert text.startswith(HEADER)
    assert text.index("1. Newer") < text.index("2. Older")
    assert "Someone else's" not in text
    assert "Company: not chosen · Stage: New (no company yet) · Status: none" in text


def test_project_line_labels(db):
    p = data.create_project(db, "GXS 2025", OWNER_ID, "Keane")
    p = data.set_company(db, p.id, "GXS Bank")
    db.execute("UPDATE outreach_project SET stage = 'match', status = 'meeting_set'")
    p = data.get_project(db, p.id)
    assert project_line(1, p) == (
        "1. GXS 2025\n   Company: GXS Bank · Stage: 3 Match · Status: meeting set"
    )


def test_split_messages_under_limit():
    lines = ["x" * 30] * 10
    parts = split_messages(lines, limit=100)
    assert all(len(m) <= 100 for m in parts)
    assert "\n".join(parts).count("x" * 30) == 10
    assert split_messages(["y" * 150], limit=100) == ["y" * 100]


async def test_create_and_status_through_app__FR_MENU_02__FR_MENU_06(cfg, db):
    """The [Review] path end to end: New -> name -> /status, through the real Application."""
    app = offline_app(cfg, db)
    flow.begin_new_project(db, OWNER_ID)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, OWNER_ID, "AI Infra Q1"))
        assert send.await_args.kwargs["text"] == project_saved_text("AI Infra Q1")
        await app.process_update(message_update(app, OWNER_ID, "/status"))
        assert "1. AI Infra Q1" in send.await_args.kwargs["text"]


async def test_stranger_cannot_create__FR_ACC_01(cfg, db):
    app = offline_app(cfg, db)
    flow.begin_new_project(db, 999)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock):
        await app.process_update(message_update(app, 999, "Sneaky"))
    assert data.list_projects(db) == []


async def test_long_name_asks_again(context, db):
    from bot.handlers.callbacks import NAME_TOO_LONG

    await on_button(make_callback_update(OWNER_ID, "menu:new"), context)
    update = make_message_update(OWNER_ID, "x" * 101)
    await on_text(update, context)
    update.effective_message.reply_text.assert_awaited_once_with(NAME_TOO_LONG)
    assert data.list_projects(db) == []
    await on_text(make_message_update(OWNER_ID, "Short"), context)
    assert [p.name for p in data.list_projects(db)] == ["Short"]


def test_split_messages_never_empty():
    assert "" not in split_messages(["z" * 150, "a"], limit=100)
