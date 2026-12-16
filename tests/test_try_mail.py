"""scripts/try_mail.py with a fake Gmail: asks before sending, labels what it finds."""

from __future__ import annotations

import importlib.util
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
