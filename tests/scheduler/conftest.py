"""The background jobs against the flow driver, a fake mailbox and a fake Telegram."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from scheduler.reminders import reminder_job
from scheduler.reply_check import reply_check_job
from tests.orchestrator.conftest import agents, bot, cfg, conn, mail  # noqa: F401


class Jobs:
    def __init__(self, bot):  # noqa: F811
        self.bot = bot
        self.telegram = MagicMock()
        self.telegram.send_message = AsyncMock()
        self.queue = MagicMock()
        self.context = SimpleNamespace(
            bot=self.telegram,
            job_queue=self.queue,
            bot_data={
                "db": bot.conn,
                "cfg": bot.cfg,
                "agents": bot.agents,
                "mail_backend_factory": lambda cfg: bot.mail,  # noqa: F811
            },
        )

    async def check(self) -> list[SimpleNamespace]:
        return await self._run(reply_check_job)

    async def remind(self) -> list[SimpleNamespace]:
        return await self._run(reminder_job)

    async def _run(self, job):
        """Run the job; return the new Telegram messages: chat, text, buttons (label: data)."""
        before = len(self.telegram.send_message.call_args_list)
        await job(self.context)
        out = []
        for call in self.telegram.send_message.call_args_list[before:]:
            markup = call.kwargs.get("reply_markup")
            rows = markup.inline_keyboard if markup else []
            out.append(
                SimpleNamespace(
                    chat=call.kwargs["chat_id"],
                    text=call.kwargs["text"],
                    buttons={b.text: b.callback_data for r in rows for b in r},
                )
            )
        return out

    async def press(self, message, label: str):
        action, *args = message.buttons[label].split(":")
        return await self.bot.press_data(action, *args)


@pytest.fixture
def jobs(bot) -> Jobs:  # noqa: F811
    return Jobs(bot)
