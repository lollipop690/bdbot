"""scripts/try_mail.py with a fake Gmail: asks before sending, labels what it finds."""

from __future__ import annotations

import email
import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fakes.fake_gmail import FakeGmail
from tools.gmail import GmailBackend

spec = importlib.util.spec_from_file_location(
    "try_mail", Path(__file__).resolve().parent.parent / "scripts" / "try_mail.py"
)
try_mail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(try_mail)

ME, PW = "bot@gmail.com", "pw"


@pytest.fixture
def box():
    return FakeGmail(address=ME, password=PW)


@pytest.fixture
def backend(box):
    return GmailBackend(ME, PW, smtp_factory=box.smtp, imap_factory=box.imap, sleep=lambda s: None)


def test_send_needs_yes(backend, box, capsys):
    assert try_mail.send(backend, "me2@gmail.com", ask=lambda _: "no") == 1
    assert box.messages == []
    assert "Not sent" in capsys.readouterr().out


def test_send_then_check_labels(backend, box, capsys):
    assert try_mail.send(backend, "me2@gmail.com", ask=lambda _: "yes") == 0
    sent = box.messages[0]
    box.deliver("me2@gmail.com", "Re: BDBot test email", in_reply_to=sent.message_id)
    box.deliver("me2@gmail.com", "A fresh email")
    capsys.readouterr()
    try_mail.check(backend, str(sent.thread_id), "me2@gmail.com")
    out = capsys.readouterr().out
    assert "[In the same thread]" in out and "[Separate email (new thread)]" in out
    assert PW not in out


def test_usage_on_bad_args(capsys):
    assert try_mail.main([]) == 2
    assert "try_mail.py send" in capsys.readouterr().out


def _answers(*replies):
    it = iter(replies)
    return lambda _prompt: next(it)


def test_reply_goes_to_thread_of_latest_message__FR_GML_08(backend, box, capsys):
    """They reply in the thread, then write a separate email: the answer goes to the new one."""
    try_mail.send(backend, "me2@gmail.com", ask=lambda _: "yes")
    first = box.messages[0]
    box.deliver("me2@gmail.com", "Re: BDBot test email", in_reply_to=first.message_id)
    fresh = box.deliver("me2@gmail.com", "A fresh email")
    assert try_mail.reply(backend, str(first.thread_id), "me2@gmail.com",
                          ask=_answers("", "yes")) == 0
    sent = box.messages[-1]
    assert sent.sender == "bot@gmail.com" and sent.thread_id == fresh.thread_id
    msg = email.message_from_bytes(sent.raw)
    assert msg["In-Reply-To"] == fresh.message_id
    assert msg["Subject"] == "Re: A fresh email"
    assert "Separate email (new thread)" in capsys.readouterr().out


def test_reply_back_in_original_thread__FR_GML_08(backend, box):
    try_mail.send(backend, "me2@gmail.com", ask=lambda _: "yes")
    first = box.messages[0]
    fresh = box.deliver("me2@gmail.com", "A fresh email")
    later = datetime.now(UTC) + timedelta(minutes=1)
    box.deliver("me2@gmail.com", "Re: BDBot test email", in_reply_to=first.message_id, date=later)
    try_mail.reply(backend, str(first.thread_id), "me2@gmail.com", ask=_answers("Hi", "yes"))
    sent = box.messages[-1]
    assert sent.thread_id == first.thread_id != fresh.thread_id


def test_reply_needs_yes_and_something_to_answer(backend, box, capsys):
    try_mail.send(backend, "me2@gmail.com", ask=lambda _: "yes")
    first = box.messages[0]
    assert try_mail.reply(backend, str(first.thread_id), "me2@gmail.com",
                          ask=_answers("", "yes")) == 1
    assert "Nothing to answer" in capsys.readouterr().out
    box.deliver("me2@gmail.com", "Re: BDBot test email", in_reply_to=first.message_id)
    count = len(box.messages)
    assert try_mail.reply(backend, str(first.thread_id), "me2@gmail.com",
                          ask=_answers("", "no")) == 1
    assert len(box.messages) == count
