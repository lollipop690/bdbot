"""A driver for the stage flow: press buttons by label, type text, read the screens.

No Telegram, no network, no AI: SampleAgents (wrapped to count calls) and a fake
mailbox that records what would be sent.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from cryptography.fernet import Fernet

from agents.samples import SampleAgents
from config import Config
from orchestrator import flow
from orchestrator.context import Ctx
from orchestrator.screens import Screen
from storage.db import connect
from tools import data
from tools.mail import FoundReply, MailMessage, OutgoingEmail, SentEmail

OWNER_ID = 111
OWNER_NAME = "Keane"


class CountingAgents(SampleAgents):
    """SampleAgents that records every call, to check saved outputs are reused."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattribute__(self, name):
        attr = super().__getattribute__(name)
        if callable(attr) and not name.startswith("_") and name in SampleAgents.__dict__:
            calls = super().__getattribute__("calls")

            async def wrapper(*args, **kwargs):
                calls.append(name)
                return await attr(*args, **kwargs)

            return wrapper
        return attr


@dataclass
class FakeMailbox:
    """Stands in for the Gmail backend. `fail` raises that error on send."""

    address: str = "bot@gmail.com"
    sent: list[OutgoingEmail] = field(default_factory=list)
    fail: Exception | None = None
    thread_id: str | None = "T1"
    refused: list[str] = field(default_factory=list)
    inbox: list[FoundReply] = field(default_factory=list)  # found by the next checks
    check_fail: Exception | None = None
    filed_later: str | None = None  # the thread find_thread knows
    watches: list = field(default_factory=list)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))

    def verify_login(self) -> str:
        return self.address

    def send_email(self, email: OutgoingEmail) -> SentEmail:
        if self.fail is not None:
            raise self.fail
        self.sent.append(email)
        return SentEmail(f"<m{next(self._ids)}@bot>", self.thread_id, list(self.refused))

    def get_thread(self, thread_id):
        return []

    def find_thread(self, message_id):
        return self.filed_later

    def check_replies(self, watch):
        self.watches.append(watch)
        if self.check_fail is not None:
            raise self.check_fail
        out = []
        for f in self.inbox:
            m = f.message
            if m.message_id in watch.known_ids or m.thread_id in watch.ignore_threads:
                continue
            if m.thread_id in watch.threads:
                out.append(FoundReply(m, same_thread=True))
            elif not f.same_thread:
                out.append(f)
        return out

    def receive(self, body="Sounds good. Can we meet?", *, thread="T1", sender="jane@acme.com",
                subject="Re: MLDA x Acme", date=None, new_thread=False, answers=None):
        """A message from the company, seen by the next check."""
        n = next(self._ids)
        self.inbox.append(FoundReply(
            MailMessage(f"<in{n}@acme>", thread, sender, [self.address], [], subject,
                        date or datetime.now(UTC), body, answers), same_thread=not new_thread))


class Driver:
    """Runs the flow like the bot does, keeping the last screens."""

    def __init__(self, conn, cfg, agents, mail: FakeMailbox, user_id: int = OWNER_ID):
        self.conn, self.cfg, self.agents, self.mail = conn, cfg, agents, mail
        self.user_id = user_id
        self.said: list[str] = []
        self.screens: list[Screen] = []

    def ctx(self) -> Ctx:
        async def say(text: str) -> None:
            self.said.append(text)

        return Ctx(
            conn=self.conn,
            cfg=self.cfg,
            agents=self.agents,
            chat_id=self.user_id,
            user_id=self.user_id,
            user_name=OWNER_NAME,
            mail_factory=lambda cfg: self.mail,
            say=say,
        )

    @property
    def text(self) -> str:
        return "\n---\n".join(s.text for s in self.screens)

    def labels(self) -> list[str]:
        return [b.label for scr in self.screens for row in scr.buttons for b in row]

    def find(self, label: str):
        """The button whose label is `label` or starts with it, in the last screens."""
        for scr in reversed(self.screens):
            for row in scr.buttons:
                for b in row:
                    if b.label == label or b.label.startswith(label):
                        return b
        raise AssertionError(f"no button {label!r}; have {self.labels()}")

    async def press(self, label: str) -> list[Screen]:
        b = self.find(label)
        return await self.press_data(b.action, *b.args)

    async def press_data(self, action: str, *args) -> list[Screen]:
        self.screens = await flow.press(self.ctx(), action, [str(a) for a in args])
        return self.screens

    async def type(self, text: str) -> list[Screen]:
        self.screens = await flow.handle_text(self.ctx(), text)
        return self.screens

    async def command(self, name: str) -> list[Screen]:
        fn = {
            "back": flow.back_command,
            "cancel": flow.cancel_command,
            "update_status": flow.update_status_command,
        }[name]
        self.screens = await fn(self.ctx())
        return self.screens

    def project(self, pid: int | None = None):
        if pid is None:
            pid = data.get_chat_state(self.conn, self.user_id).project_id
        return data.get_project(self.conn, pid)

    # --- shortcuts through the flow ---

    async def new_project(self, name: str = "AI Infra Q1"):
        await self.press_data("menu", "new")
        await self.type(name)
        return self.project()

    async def to_research(self, company: str = "Acme Robotics", name: str = "P"):
        await self.new_project(name)
        await self.press("I have a company")
        await self.type(company)
        return self.project()

    async def to_email_draft(self, company: str = "Acme Robotics", to: str = "jane@acme.com"):
        await self.to_research(company)
        await self.press("Continue")
        await self.press("Approve")
        await self.press("Understand")
        await self.press("Change To")
        await self.type(to)
        await self.press("Continue")
        return self.project()

    async def to_sent(self, company: str = "Acme Robotics", to: str = "jane@acme.com"):
        await self.to_email_draft(company, to)
        await self.press("Approve & Send")
        return self.project()


@pytest.fixture
def cfg() -> Config:
    return Config(
        telegram_bot_token="123456:TEST-TOKEN",
        anthropic_api_key="test-anthropic-key",
        token_encryption_key=Fernet.generate_key().decode(),
        allowlist_telegram_ids=(OWNER_ID,),
        mail_provider="gmail",
        gmail_address="bot@gmail.com",
        gmail_app_password="testpassword",
    )


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "bdbot.db")
    yield c
    c.close()


@pytest.fixture
def mail() -> FakeMailbox:
    return FakeMailbox()


@pytest.fixture
def agents() -> CountingAgents:
    return CountingAgents()


@pytest.fixture
def bot(conn, cfg, agents, mail) -> Driver:
    """The flow with the mailbox connected (as after /setup)."""
    data.set_mailbox(conn, "gmail", "bot@gmail.com", "connected")
    return Driver(conn, cfg, agents, mail)
