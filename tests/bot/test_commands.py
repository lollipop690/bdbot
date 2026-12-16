"""Commands registered in Telegram and routed to handlers (TR-14)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from telegram.error import NetworkError
from telegram.ext import ExtBot

from bot.main import COMMANDS, build_app, post_init
from orchestrator.projects import NO_PROJECTS
from orchestrator.screens import NO_OPEN

from .conftest import OWNER_ID, message_update, offline_app

TR_14_COMMANDS = ["setup", "account", "start", "status", "update_status", "back", "cancel"]


def test_command_list_matches__TR_14():
    assert [name for name, _ in COMMANDS] == TR_14_COMMANDS
    for name, text in COMMANDS:
        assert 1 <= len(text) <= 256 and name.islower()


async def test_post_init_registers_commands__TR_14(cfg, db):
    app = build_app(cfg, db)
    with patch.object(ExtBot, "set_my_commands", new_callable=AsyncMock) as set_cmds:
        await post_init(app)
    sent = set_cmds.await_args.args[0]
    assert [c.command for c in sent] == TR_14_COMMANDS


async def test_post_init_failure_does_not_stop_the_bot__TR_14(cfg, db, caplog):
    app = build_app(cfg, db)
    with patch.object(ExtBot, "set_my_commands", new_callable=AsyncMock) as set_cmds:
        set_cmds.side_effect = NetworkError("down")
        await post_init(app)  # no exception
    assert "could not register" in caplog.text


def test_build_app_uses_post_init__TR_14(cfg, db):
    assert build_app(cfg, db).post_init is post_init


async def _reply_to(cfg, text: str) -> str:
    app = offline_app(cfg)
    with patch.object(ExtBot, "send_message", new_callable=AsyncMock) as send:
        await app.process_update(message_update(app, OWNER_ID, text))
    return send.await_args.kwargs["text"]


@pytest.mark.parametrize("command", ["back", "cancel"])
async def test_commands_with_no_open_project__TR_14(cfg, command):
    assert await _reply_to(cfg, f"/{command}") == NO_OPEN


async def test_update_status_with_space__TR_14__FR_STS_02(cfg):
    assert await _reply_to(cfg, "/update status") == NO_PROJECTS
    assert await _reply_to(cfg, "/update_status") == NO_PROJECTS


async def test_unknown_command_says_what_to_do(cfg):
    assert "/start" in await _reply_to(cfg, "/nonsense")
