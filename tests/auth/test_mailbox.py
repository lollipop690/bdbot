"""Mailbox connection state, pause and resume (FR-GML-01 to 04, NFR-INT-01)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from cryptography.fernet import Fernet

from auth import mailbox
from config import Config
from storage.db import connect
from tests.fakes.fake_gmail import FakeGmail
from tools import data
from tools.gmail import GmailBackend
from tools.mail import OutgoingEmail, RecipientNotAllowed, ReplyWatch

ME, PASSWORD = "bot@gmail.com", "abcdefghijklmnop"


def make_cfg(**kw) -> Config:
    return Config(
        telegram_bot_token="1:T",
        anthropic_api_key="k",
        token_encryption_key=Fernet.generate_key().decode(),
        allowlist_telegram_ids=(111,),
        mail_provider="gmail",
        gmail_address=ME,
        gmail_app_password=kw.pop("password", PASSWORD),
        **kw,
    )


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "bdbot.db")
    yield c
    c.close()


@pytest.fixture
def box():
    return FakeGmail(address=ME, password=PASSWORD)


def factory(box):
    def make(cfg: Config) -> GmailBackend:
        return GmailBackend(
            cfg.gmail_address, cfg.gmail_app_password,
            test_recipients=cfg.gmail_test_recipients,
            smtp_factory=box.smtp, imap_factory=box.imap, sleep=lambda s: None,
        )
    return make


EMAIL = OutgoingEmail(to=["jane@acme.com"], subject="Hi", body="Hello")


async def test_connect_ok__FR_GML_01(conn, box):
    cfg = make_cfg()
    assert not mailbox.mailbox_ready(conn, cfg)
    result = await mailbox.connect(conn, cfg, factory(box))
    assert (result.ok, result.address) == (True, ME)
    assert mailbox.mailbox_ready(conn, cfg)
    assert box.messages == []


async def test_connect_rejected__FR_GML_02(conn, box):
    cfg = make_cfg(password="wrong")
    result = await mailbox.connect(conn, cfg, factory(box))
    assert (result.ok, result.problem) == (False, "rejected")
    assert data.get_mailbox(conn).state == "rejected"
    assert not mailbox.mailbox_ready(conn, cfg)


async def test_connect_unreachable_keeps_state(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    box.imap_down = True
    result = await mailbox.connect(conn, cfg, factory(box))
    assert result.problem == "unreachable"
    assert data.get_mailbox(conn).state == "connected"


async def test_sending_blocked_until_setup__FR_GML_01__NFR_INT_01(conn, box):
    with pytest.raises(mailbox.MailboxNotReady):
        await mailbox.send(conn, make_cfg(), EMAIL, factory(box))
    assert box.messages == []


async def test_disconnect_blocks_mail__FR_GML_03(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    mailbox.disconnect(conn, cfg)
    assert data.get_mailbox(conn).state == "disconnected"
    with pytest.raises(mailbox.MailboxNotReady):
        await mailbox.send(conn, cfg, EMAIL, factory(box))


async def test_changed_address_needs_setup_again(conn, box):
    await mailbox.connect(conn, make_cfg(), factory(box))
    other = Config(**{**make_cfg().__dict__, "gmail_address": "new@gmail.com"})
    assert not mailbox.mailbox_ready(conn, other)


async def test_send_ok(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    sent = await mailbox.send(conn, cfg, EMAIL, factory(box))
    assert sent.thread_id


async def test_rejected_during_send_pauses_and_notifies_once__FR_GML_04__NFR_INT_01(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    box.password = "changed-in-google"  # the app password was deleted
    with pytest.raises(mailbox.LoginRejected) as first:
        await mailbox.send(conn, cfg, EMAIL, factory(box))
    assert first.value.notify_owner is True
    assert data.get_mailbox(conn).state == "rejected"
    # Paused now: the next try does not reach Gmail and sends no second notice.
    with pytest.raises(mailbox.MailboxNotReady):
        await mailbox.send(conn, cfg, EMAIL, factory(box))
    assert mailbox.login_rejected(conn, cfg) is False


async def test_reconnect_after_fix_resumes__FR_GML_04(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    box.password = "new-password"
    with pytest.raises(mailbox.LoginRejected):
        await mailbox.send(conn, cfg, EMAIL, factory(box))
    fixed = make_cfg(password="new-password")
    assert (await mailbox.connect(conn, fixed, factory(box))).ok
    assert mailbox.mailbox_ready(conn, fixed)
    assert data.get_mailbox(conn).notified is False  # a later rejection notifies again


async def test_rejected_during_reply_check__FR_GML_04(conn, box):
    cfg = make_cfg()
    await mailbox.connect(conn, cfg, factory(box))
    box.password = "x"
    watch = ReplyWatch(threads=["1"], addresses=["jane@acme.com"], since=datetime.now(UTC))
    with pytest.raises(mailbox.LoginRejected) as err:
        await mailbox.check_replies(conn, cfg, watch, factory(box))
    assert err.value.notify_owner


async def test_guard_applies_through_send__FR_GML_05(conn, box):
    cfg = make_cfg(gmail_test_recipients=("me2@gmail.com",))
    await mailbox.connect(conn, cfg, factory(box))
    with pytest.raises(RecipientNotAllowed):
        await mailbox.send(conn, cfg, EMAIL, factory(box))
    assert box.messages == []
