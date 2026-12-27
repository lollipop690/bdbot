"""Mailbox connection: /setup, /account, and a rejected login.

The app password lives only in .env (NFR-SEC-05). The database keeps just the
address and state: connected, disconnected (Disconnect) or rejected (Gmail refused
the login; FR-GML-04). Sending and reply checks run only while mailbox_ready().
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from config import Config
from storage.models import Mailbox
from tools import data
from tools.mail import (
    FoundReply,
    MailAuthError,
    MailBackend,
    MailError,
    MailUnavailable,
    OutgoingEmail,
    ReplyWatch,
    SentEmail,
    check_recipients,
    get_backend,
)

log = logging.getLogger(__name__)

BackendFactory = Callable[[Config], MailBackend]


class MailboxNotReady(MailError):
    """Sending is blocked: /setup has not succeeded, or the mailbox was disconnected or
    rejected (FR-GML-01, FR-GML-03, FR-GML-04)."""


@dataclass(frozen=True)
class ConnectResult:
    ok: bool
    address: str
    problem: str | None = None  # "rejected", "unreachable" or "failed"


async def connect(
    conn: sqlite3.Connection, cfg: Config, backend_factory: BackendFactory = get_backend
) -> ConnectResult:
    """/setup and Reconnect: check the login without sending anything (FR-GML-01)."""
    address = cfg.gmail_address or ""
    try:
        backend = backend_factory(cfg)
        address = await asyncio.to_thread(backend.verify_login)
    except MailAuthError:
        # FR-GML-02: blocked until a new app password works. The owner is told now.
        data.set_mailbox(conn, cfg.mail_provider, address, "rejected", notified=True)
        log.warning("mail login rejected")
        return ConnectResult(False, address, "rejected")
    except MailUnavailable:
        log.warning("mail server unreachable", exc_info=True)
        return ConnectResult(False, address, "unreachable")
    except Exception:
        log.exception("mail check failed")
        return ConnectResult(False, address, "failed")
    data.set_mailbox(conn, cfg.mail_provider, address, "connected")
    log.info("mailbox connected")
    return ConnectResult(True, address)


def disconnect(conn: sqlite3.Connection, cfg: Config) -> None:
    """FR-GML-03: stop using the mailbox until /setup succeeds again."""
    current = data.get_mailbox(conn)
    address = current.address if current else (cfg.gmail_address or "")
    data.set_mailbox(conn, cfg.mail_provider, address, "disconnected")
    log.info("mailbox disconnected")


def status(conn: sqlite3.Connection) -> Mailbox | None:
    return data.get_mailbox(conn)


def mailbox_ready(conn: sqlite3.Connection, cfg: Config) -> bool:
    """True only when /setup succeeded for the mailbox now in .env and nothing has
    stopped it since. Sending and reply checks call this first (FR-GML-01, FR-GML-04)."""
    m = data.get_mailbox(conn)
    return (
        m is not None
        and m.state == "connected"
        and m.provider == cfg.mail_provider
        and m.address == (cfg.gmail_address or "")
    )


def login_rejected(conn: sqlite3.Connection, cfg: Config) -> bool:
    """A send or reply check was refused (FR-GML-04): pause mail. Returns True when the
    owner should get the Reconnect message now (once per rejection, not every check)."""
    current = data.get_mailbox(conn)
    if current is not None and current.state == "rejected" and current.notified:
        return False
    address = current.address if current else (cfg.gmail_address or "")
    data.set_mailbox(conn, cfg.mail_provider, address, "rejected", notified=True)
    log.warning("mail login rejected; mail paused until Reconnect")
    return True


class LoginRejected(MailAuthError):
    """Gmail refused the login during a send or check. notify_owner: send the Reconnect
    message now (False if it was already sent for this rejection)."""

    def __init__(self, notify_owner: bool):
        self.notify_owner = notify_owner
        super().__init__("Gmail rejected the app password")


async def _run(conn: sqlite3.Connection, cfg: Config, backend_factory: BackendFactory, call):
    if not mailbox_ready(conn, cfg):
        raise MailboxNotReady("the mailbox is not connected")
    backend = backend_factory(cfg)
    try:
        return await asyncio.to_thread(call, backend)
    except MailAuthError as err:
        raise LoginRejected(login_rejected(conn, cfg)) from err


async def send(
    conn: sqlite3.Connection,
    cfg: Config,
    email: OutgoingEmail,
    backend_factory: BackendFactory = get_backend,
) -> SentEmail:
    """Send through the connected mailbox (FR-GML-06).

    Raises MailboxNotReady while mail is paused, and LoginRejected when Gmail refuses
    the login (the mailbox is then marked rejected). Either way nothing was sent and
    the caller keeps the draft unsent (FR-GML-04, NFR-INT-01).
    """
    # FR-GML-05 here too, so every backend (and Outlook later) keeps the guard.
    check_recipients(email, cfg.gmail_test_recipients)
    return await _run(conn, cfg, backend_factory, lambda b: b.send_email(email))


async def find_thread(
    conn: sqlite3.Connection,
    cfg: Config,
    message_id: str,
    backend_factory: BackendFactory = get_backend,
) -> str | None:
    """The thread of a sent email whose thread was not known at send time (FR-GML-06)."""
    return await _run(conn, cfg, backend_factory, lambda b: b.find_thread(message_id))


async def check_replies(
    conn: sqlite3.Connection,
    cfg: Config,
    watch: ReplyWatch,
    backend_factory: BackendFactory = get_backend,
) -> list[FoundReply]:
    """One project's reply check (FR-GML-06, FR-GML-07); paused like send()."""
    return await _run(conn, cfg, backend_factory, lambda b: b.check_replies(watch))
