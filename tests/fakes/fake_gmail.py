"""A fake Gmail (SMTP + IMAP) for tests: no network, no real mail.

FakeGmail holds the mailbox. Pass fake.smtp and fake.imap to GmailBackend as the
factories. It understands only the commands tools/gmail.py sends.
"""

from __future__ import annotations

import email
import email.policy
import imaplib
import itertools
import re
import smtplib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid, parseaddr, parsedate_to_datetime

ALL_MAIL = "[Gmail]/All Mail"


@dataclass
class Stored:
    uid: int
    thread_id: int
    raw: bytes
    message_id: str
    sender: str
    date: datetime


@dataclass
class FakeGmail:
    address: str
    password: str
    folder_name: str = ALL_MAIL
    messages: list[Stored] = field(default_factory=list)
    sent_ok: bool = True  # False: SMTP send fails after login
    imap_down: bool = False  # True: IMAP cannot be reached
    smtp_down: bool = False
    hide_sent_for: int = 0  # searches before a sent copy shows up
    break_after_send: bool = False  # connection drops after Gmail accepted the email
    smtp_login_fail: tuple[int, bytes] | None = None  # e.g. (454, b"Temporary problem")
    imap_login_fail: bytes | None = None  # e.g. b"[UNAVAILABLE] Too many connections"
    refuse: tuple[str, ...] = ()  # recipients refused while others are accepted
    body_first: bool = False  # FETCH returns BODY[] before X-GM-THRID
    hidden: int = 0
    logins: list[str] = field(default_factory=list)
    downloaded: list[int] = field(default_factory=list)  # UIDs whose whole body was read
    flagged_seen: bool = False  # set if anything tried to mark mail as read
    _uids: itertools.count = field(default_factory=lambda: itertools.count(1))
    _threads: itertools.count = field(default_factory=lambda: itertools.count(1000))

    # --- test helpers ---

    def store(self, msg: EmailMessage) -> Stored:
        """File a message, threading it the way Gmail does (by In-Reply-To/References)."""
        refs = [*(msg["References"] or "").split(), (msg["In-Reply-To"] or "").strip()]
        thread_id = None
        for m in self.messages:
            if m.message_id in refs:
                thread_id = m.thread_id
        if thread_id is None:
            thread_id = next(self._threads)
        if not msg["Message-ID"]:
            msg["Message-ID"] = make_msgid(domain="example.com")
        if not msg["Date"]:
            msg["Date"] = format_datetime(datetime.now(UTC))
        stored = Stored(
            uid=next(self._uids),
            thread_id=thread_id,
            raw=msg.as_bytes(),
            message_id=msg["Message-ID"].strip(),
            sender=parseaddr(msg["From"])[1].lower(),
            date=parsedate_to_datetime(msg["Date"]),
        )
        self.messages.append(stored)
        return stored

    def deliver(
        self,
        sender: str,
        subject: str,
        body: str = "Hello",
        in_reply_to: str | None = None,
        date: datetime | None = None,
    ) -> Stored:
        """An email arriving from someone else."""
        msg = EmailMessage()
        msg["From"] = sender
        msg["To"] = self.address
        msg["Subject"] = subject
        if date is not None:
            msg["Date"] = format_datetime(date)
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
            msg["References"] = in_reply_to
        msg.set_content(body)
        return self.store(msg)

    def by_message_id(self, message_id: str) -> Stored:
        return next(m for m in self.messages if m.message_id == message_id)

    # --- factories passed to GmailBackend ---

    def smtp(self, host, port, context=None, timeout=None):
        assert (host, port) == ("smtp.gmail.com", 465) and context is not None
        if self.smtp_down:
            raise OSError("network down")
        return _FakeSMTP(self)

    def imap(self, host, port, ssl_context=None, timeout=None):
        assert (host, port) == ("imap.gmail.com", 993) and ssl_context is not None
        if self.imap_down:
            raise OSError("network down")
        return _FakeIMAP(self)


class _FakeSMTP:
    def __init__(self, box: FakeGmail):
        self.box = box

    def login(self, user, password):
        self.box.logins.append("smtp")
        if self.box.smtp_login_fail:
            raise smtplib.SMTPAuthenticationError(*self.box.smtp_login_fail)
        if (user, password) != (self.box.address, self.box.password):
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

    def send_message(self, msg):
        if not self.box.sent_ok:
            raise smtplib.SMTPServerDisconnected("connection lost")
        # Gmail files the sent copy in All Mail with the same Message-ID.
        copy = email.message_from_bytes(msg.as_bytes(), policy=email.policy.default)
        self.box.store(copy)
        self.box.hidden = self.box.hide_sent_for
        if self.box.break_after_send:
            raise smtplib.SMTPServerDisconnected("connection lost after DATA")
        return {a: (550, b"No such user") for a in self.box.refuse}

    def quit(self):
        pass


class _FakeIMAP:
    def __init__(self, box: FakeGmail):
        self.box = box
        self.selected = False
        self.readonly = False

    def login(self, user, password):
        self.box.logins.append("imap")
        if self.box.imap_login_fail:
            raise imaplib.IMAP4.error(self.box.imap_login_fail)
        if (user, password) != (self.box.address, self.box.password):
            raise imaplib.IMAP4.error(b"[AUTHENTICATIONFAILED] Invalid credentials (Failure)")
        return "OK", [b"Logged in"]

    def list(self):
        return "OK", [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\HasNoChildren \\All) "/" "' + self.box.folder_name.encode() + b'"',
            b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"',
        ]

    def select(self, name, readonly=False):
        if name.strip('"') != self.box.folder_name:
            return "NO", [b"Unknown folder"]
        self.selected, self.readonly = True, readonly
        return "OK", [str(len(self.box.messages)).encode()]

    def noop(self):
        return "OK", [b""]

    def uid(self, command, *args):
        assert self.selected
        if command == "SEARCH":
            return "OK", [b" ".join(str(m.uid).encode() for m in self._search(args))]
        if command == "FETCH":
            uids = {int(u) for u in args[0].split(",")}
            if "BODY.PEEK[HEADER.FIELDS (MESSAGE-ID FROM)]" in args[1]:
                out = []
                for m in self.box.messages:
                    if m.uid in uids:
                        msg = email.message_from_bytes(m.raw, policy=email.policy.default)
                        head = f"Message-ID: {msg['Message-ID']}\r\nFrom: {msg['From']}\r\n\r\n"
                        out += [(f"{m.uid} (X-GM-THRID {m.thread_id} UID {m.uid} BODY[HEADER]".encode(), head.encode()), b")"]
                return "OK", out
            self.box.downloaded += sorted(uids)
            assert "BODY.PEEK[]" in args[1], "must not mark mail as read"
            out = []
            for m in self.box.messages:
                if m.uid in uids:
                    if self.box.body_first:
                        meta = f"{m.uid} (UID {m.uid} BODY[] {{{len(m.raw)}}}"
                        out += [(meta.encode(), m.raw), f" X-GM-THRID {m.thread_id})".encode()]
                    else:
                        meta = f"{m.uid} (UID {m.uid} X-GM-THRID {m.thread_id} BODY[] {{{len(m.raw)}}}"
                        out += [(meta.encode(), m.raw), b")"]
            return "OK", out
        if command == "STORE":
            self.box.flagged_seen = True
        return "BAD", [b"unknown command"]

    def _search(self, args):
        args = list(args)
        if args[0] == "X-GM-THRID":
            return [m for m in self.box.messages if str(m.thread_id) == args[1]]
        if args[0] == "X-GM-RAW":
            wanted = re.match(r'^"rfc822msgid:(.+)"$', args[1]).group(1)
            if self.box.hidden > 0:
                self.box.hidden -= 1
                return []
            return [m for m in self.box.messages if m.message_id.strip("<>") == wanted]
        if args[0] == "SINCE" and args[2] == "FROM":
            day = datetime.strptime(args[1], "%d-%b-%Y").date()
            who = args[3].strip('"').lower()
            return [m for m in self.box.messages if m.date.date() >= day and who in m.sender]
        raise AssertionError(f"unexpected search {args}")

    def logout(self):
        return "BYE", [b""]
