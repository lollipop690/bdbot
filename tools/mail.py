"""Mail layer: one interface for every mailbox (TR-18).

The rest of the bot only uses what is here: send_email, get_thread and
check_replies on the backend from get_backend(), the shared record types, the
errors, and the test-address guard. MAIL_PROVIDER picks the backend: gmail now,
outlook later (Stage 12, optional). All backend calls block; call them with
asyncio.to_thread from async code.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from config import Config
from tools.signoff import Signoff

# FR-GML-07: on these domains a domain match would catch strangers, so only exact
# To/CC addresses count.
PUBLIC_DOMAINS = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "msn.com",
        "yahoo.com",
        "yahoo.com.sg",
        "icloud.com",
        "me.com",
        "mac.com",
        "aol.com",
        "proton.me",
        "protonmail.com",
        "gmx.com",
        "zoho.com",
        "yandex.com",
        "qq.com",
        "163.com",
        "126.com",
    }
)


class MailError(Exception):
    """Base class for mail problems. Messages never contain secrets."""


class MailAuthError(MailError):
    """The mailbox rejected the login (wrong, deleted or revoked app password)."""


class MailUnavailable(MailError):
    """The mail server could not be reached or broke off (network, timeout, outage)."""


class MailMaybeSent(MailError):
    """The connection broke while sending and the sent copy could not be found: the email
    may or may not have gone out. Check Sent Mail before trying again (no duplicates)."""


class RecipientNotAllowed(MailError):
    """An address is not on GMAIL_TEST_RECIPIENTS while the guard is on (FR-GML-05)."""

    def __init__(self, addresses: list[str]):
        self.addresses = addresses
        super().__init__("not on the test list: " + ", ".join(addresses))


@dataclass(frozen=True)
class OutgoingEmail:
    to: list[str]
    subject: str
    body: str  # plain text
    cc: list[str] = field(default_factory=list)
    # Follow-ups (FR-GML-06, FR-GML-08): the message being answered, and the thread's
    # earlier message IDs. Mail programs use these to keep the reply in the thread.
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)
    # FR-GML-09: sent as HTML + plain text with this sign-off; None = plain text only.
    signoff: Signoff | None = None


@dataclass(frozen=True)
class SentEmail:
    message_id: str
    thread_id: str | None  # None if the mailbox had not filed the sent copy yet
    refused: list[str] = field(default_factory=list)  # addresses Gmail would not deliver to


@dataclass(frozen=True)
class MailMessage:
    message_id: str
    thread_id: str
    sender: str  # lowercase address
    to: list[str]
    cc: list[str]
    subject: str
    date: datetime | None
    body: str  # plain text part (may be empty)
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FoundReply:
    """A new message from the company. same_thread=False: a separate email (FR-GML-07)."""

    message: MailMessage
    same_thread: bool

    @property
    def label(self) -> str:
        return "In the same thread" if self.same_thread else "Separate email (new thread)"


@dataclass(frozen=True)
class ReplyWatch:
    """What to look for in one project's check (FR-GML-06, FR-GML-07)."""

    threads: list[str]  # the project's linked threads
    addresses: list[str]  # the project's To and CC
    since: datetime  # the first send
    # Not related to this project, or belonging to another one.
    ignore_threads: list[str] = field(default_factory=list)
    known_ids: frozenset[str] = frozenset()  # message IDs already saved: skipped


class MailBackend(Protocol):
    address: str

    def verify_login(self) -> str:
        """Log in to sending and reading without sending anything; return the address."""

    def send_email(self, email: OutgoingEmail) -> SentEmail: ...

    def find_thread(self, message_id: str) -> str | None:
        """The thread of an email sent earlier, or None if it is not there."""

    def get_thread(self, thread_id: str) -> list[MailMessage]: ...

    def check_replies(self, watch: ReplyWatch) -> list[FoundReply]:
        """Messages from others: in the watched threads, or separate emails from the
        company's domain or addresses since `watch.since`. Already-seen filtering is
        done by the caller (tools.data.record_seen)."""


def reply_subject(subject: str) -> str:
    """Subject for a follow-up in the same thread: "Re: <subject>" (never "Re: Re:")."""
    return subject if subject[:3].lower() == "re:" else f"Re: {subject}"


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower()


def watch_rules(addresses: Iterable[str]) -> tuple[set[str], set[str]]:
    """(exact addresses, company domains) to match senders against (FR-GML-07)."""
    exact = {a.lower() for a in addresses}
    domains = {domain_of(a) for a in exact if domain_of(a) not in PUBLIC_DOMAINS}
    return exact, domains


def is_from_company(sender: str, exact: set[str], domains: set[str]) -> bool:
    sender = sender.lower()
    return sender in exact or domain_of(sender) in domains


def check_recipients(email: OutgoingEmail, allowed: Iterable[str]) -> None:
    """FR-GML-05: while the test list is not empty, every To and CC must be on it."""
    allowed_set = {a.lower() for a in allowed}
    if not allowed_set:
        return
    bad = [a for a in [*email.to, *email.cc] if a.lower() not in allowed_set]
    if bad:
        raise RecipientNotAllowed(bad)


def get_backend(cfg: Config) -> MailBackend:
    """The backend for MAIL_PROVIDER (TR-18)."""
    if cfg.mail_provider == "gmail":
        from tools.gmail import GmailBackend

        if not (cfg.gmail_address and cfg.gmail_app_password):  # load_config checks these
            raise MailError("GMAIL_ADDRESS and GMAIL_APP_PASSWORD must be set in .env.")
        return GmailBackend(
            cfg.gmail_address, cfg.gmail_app_password, test_recipients=cfg.gmail_test_recipients
        )
    raise MailError(
        f"MAIL_PROVIDER={cfg.mail_provider} is not built yet (Outlook is Stage 12). "
        "Set MAIL_PROVIDER=gmail in .env."
    )
