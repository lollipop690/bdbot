"""Gmail backend: SMTP to send, IMAP to read, with an app password (TR-17).

- Sending: smtp.gmail.com:465 over TLS. Gmail files a copy in Sent Mail; the
  bot then finds that copy over IMAP by its Message-ID to learn Gmail's thread ID
  (X-GM-THRID), which is the project's thread (FR-GML-06).
- Reading: imap.gmail.com:993 over TLS, the All Mail folder opened read-only
  (EXAMINE) and bodies fetched with BODY.PEEK, so nothing is marked as read.
- The app password is used only to log in. It is never logged or put in an
  error message (NFR-SEC-05).

Every method blocks; call it with asyncio.to_thread from async code.
"""

from __future__ import annotations

import email
import email.policy
import imaplib
import logging
import re
import smtplib
import ssl
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime, getaddresses, make_msgid, parseaddr, parsedate_to_datetime

from tools.mail import (
    FoundReply,
    MailAuthError,
    MailError,
    MailMaybeSent,
    MailMessage,
    MailUnavailable,
    OutgoingEmail,
    ReplyWatch,
    SentEmail,
    check_recipients,
    domain_of,
    is_from_company,
    watch_rules,
)
from tools.signoff import full_html, full_text, html_to_text

log = logging.getLogger(__name__)

SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 465
IMAP_HOST, IMAP_PORT = "imap.gmail.com", 993
TIMEOUT = 30  # seconds per network call
FIND_SENT_TRIES = 5  # Gmail may take a moment to file the sent copy
FIND_SENT_WAIT = 1.0  # seconds between tries

_LIST_LINE = re.compile(rb'^\((?P<flags>[^)]*)\) (?:"[^"]*"|NIL) (?P<name>.+)$')
_THRID = re.compile(rb"X-GM-THRID (\d+)")
_UID = re.compile(rb"\bUID (\d+)")
_HIDDEN_START = re.compile(r"<(style|script|head)\b", re.IGNORECASE)
_HIDDEN_END = {
    tag: re.compile(rf"</{tag}\s*>", re.IGNORECASE) for tag in ("style", "script", "head")
}
MAX_HTML = 200_000  # characters of an HTML body that are read
FETCH_AT_ONCE = 100  # messages per command: Gmail limits the length of a command
_HTML_BREAK = re.compile(r"<br\s*/?>|</(?:p|div|tr|li|h[1-6])\s*>", re.IGNORECASE)
_IMAP_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _imap_date(when: datetime) -> str:
    """IMAP SINCE date, e.g. 16-Dec-2026 (no locale)."""
    return f"{when.day:02d}-{_IMAP_MONTHS[when.month - 1]}-{when.year}"


def _quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _bare_id(message_id: str) -> str:
    return message_id.strip().strip("<>")


class GmailBackend:
    """One Gmail mailbox. Opens a fresh connection per call (calls are rare)."""

    def __init__(
        self,
        address: str,
        app_password: str,
        *,
        test_recipients: Iterable[str] = (),
        smtp_factory: Callable[..., smtplib.SMTP] = smtplib.SMTP_SSL,
        imap_factory: Callable[..., imaplib.IMAP4] = imaplib.IMAP4_SSL,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.address = address.lower()
        self._password = app_password
        self.test_recipients = tuple(test_recipients)
        self._smtp_factory = smtp_factory
        self._imap_factory = imap_factory
        self._sleep = sleep

    def __repr__(self) -> str:  # never show the password
        return f"GmailBackend({self.address!r})"

    # --- connections ---

    def _smtp(self) -> smtplib.SMTP:
        try:
            smtp = self._smtp_factory(
                SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=TIMEOUT
            )
        except (OSError, smtplib.SMTPException) as err:
            raise MailUnavailable("could not reach Gmail's sending server") from err
        try:
            smtp.login(self.address, self._password)
        except smtplib.SMTPAuthenticationError as err:
            _close_smtp(smtp)
            # Only 534/535 mean the password is wrong; others (e.g. 454) are temporary.
            if err.smtp_code in (534, 535):
                raise MailAuthError("Gmail rejected the app password") from err
            raise MailUnavailable("Gmail's sending server is busy; try again later") from err
        except (OSError, smtplib.SMTPException) as err:
            _close_smtp(smtp)
            raise MailUnavailable("Gmail's sending server broke off") from err
        return smtp

    def _imap(self) -> imaplib.IMAP4:
        try:
            imap = self._imap_factory(
                IMAP_HOST, IMAP_PORT, ssl_context=ssl.create_default_context(), timeout=TIMEOUT
            )
        except (OSError, imaplib.IMAP4.error) as err:
            raise MailUnavailable("could not reach Gmail's reading server") from err
        try:
            imap.login(self.address, self._password)
        except imaplib.IMAP4.abort as err:
            _close_imap(imap)
            raise MailUnavailable("Gmail's reading server broke off") from err
        except imaplib.IMAP4.error as err:
            _close_imap(imap)
            # Only a credentials failure means the password is wrong; "too many
            # connections" or [UNAVAILABLE] are temporary.
            text = str(err).upper()
            if "AUTHENTICATIONFAILED" in text or "INVALID CREDENTIALS" in text:
                raise MailAuthError("Gmail rejected the app password") from err
            raise MailUnavailable("Gmail's reading server is busy; try again later") from err
        except OSError as err:
            _close_imap(imap)
            raise MailUnavailable("Gmail's reading server broke off") from err
        try:
            self._select_all_mail(imap)
        except Exception:
            _close_imap(imap)
            raise
        return imap

    def _select_all_mail(self, imap: imaplib.IMAP4) -> None:
        """Open All Mail read-only. Its name depends on the Gmail language, so find the
        folder flagged \\All; fall back to the English name."""
        name = '"[Gmail]/All Mail"'
        typ, lines = _call(imap.list)
        for line in lines if typ == "OK" else []:
            if not isinstance(line, bytes):
                continue
            match = _LIST_LINE.match(line)
            if match and b"\\All" in match.group("flags").split():
                name = match.group("name").decode()
                break
        typ, _ = _call(imap.select, name, readonly=True)
        if typ != "OK":
            raise MailError("could not open Gmail's All Mail folder")

    # --- MailBackend ---

    def verify_login(self) -> str:
        """FR-GML-01: log in to sending and reading, send nothing."""
        _close_smtp(self._smtp())
        _close_imap(self._imap())
        return self.address

    def send_email(self, out: OutgoingEmail) -> SentEmail:
        """Send one email; return its Message-ID and Gmail thread ID (FR-GML-06).

        FR-GML-05 is checked first, so a refused address never reaches Gmail.
        Once Gmail has accepted the email this never raises: a failed thread lookup
        returns thread_id=None. If the connection breaks mid-send, the sent copy is looked
        for first; MailMaybeSent if it cannot be found. Addresses Gmail refused while
        others were accepted are returned in `refused`.
        """
        check_recipients(out, self.test_recipients)
        if not out.to:
            raise MailError("the email has no To address")
        try:
            msg = self._build(out)
        except ValueError as err:  # e.g. a newline inside a header
            raise MailError("the email has a bad address or subject") from err
        message_id = msg["Message-ID"]
        smtp = self._smtp()
        try:
            refused = smtp.send_message(msg) or {}
        except smtplib.SMTPRecipientsRefused as err:
            raise MailError(
                "Gmail refused these addresses: " + ", ".join(sorted(err.recipients))
            ) from err
        except (smtplib.SMTPSenderRefused, smtplib.SMTPDataError) as err:
            # A clear refusal reply: nothing was sent.
            raise MailUnavailable("Gmail did not accept the email") from err
        except (OSError, smtplib.SMTPException) as err:
            # The connection broke mid-send: the email may already be out. Look before
            # saying it failed, so a retry never sends a duplicate.
            thread_id = self._safe_find_thread(message_id)
            if thread_id is None:
                raise MailMaybeSent(
                    "the connection broke while sending; check Sent Mail before sending again"
                ) from err
            log.info("email sent (confirmed after a broken connection)")
            return SentEmail(message_id=message_id, thread_id=thread_id)
        finally:
            _close_smtp(smtp)
        log.info("email sent")
        return SentEmail(
            message_id=message_id,
            thread_id=self._safe_find_thread(message_id),
            refused=sorted(refused),
        )

    def _safe_find_thread(self, message_id: str) -> str | None:
        """Thread of a sent email. Never raises: the email is already sent."""
        try:
            return self.find_thread(message_id)
        except Exception:
            log.warning("email sent, but its thread ID could not be read yet", exc_info=True)
            return None

    def get_thread(self, thread_id: str) -> list[MailMessage]:
        """Every message in the thread, oldest first."""
        imap = self._imap()
        try:
            uids = self._search(imap, "X-GM-THRID", thread_id)
            return self._fetch(imap, uids)
        finally:
            _close_imap(imap)

    def check_replies(self, watch: ReplyWatch) -> list[FoundReply]:
        """New mail from others in the watched threads, plus separate emails from the
        company's domain or addresses since the first send (FR-GML-06, FR-GML-07)."""
        threads = set(watch.threads)
        ignore = set(watch.ignore_threads)
        exact, domains = watch_rules(watch.addresses)
        since = watch.since if watch.since.tzinfo else watch.since.replace(tzinfo=UTC)
        imap = self._imap()
        try:
            uids: set[bytes] = set()
            for thread_id in threads:
                uids.update(self._search(imap, "X-GM-THRID", thread_id))
            # SINCE is a date in Gmail's own time zone: start a day early, then filter exactly.
            day = _imap_date(since.astimezone(UTC) - timedelta(days=1))
            for who in sorted(exact) + [f"@{d}" for d in sorted(domains)]:
                uids.update(self._search(imap, "SINCE", day, "FROM", _quote(who)))
            uids -= self._already_known(imap, uids, watch.known_ids, ignore - threads)
            messages = self._fetch(imap, sorted(uids, key=int))
        finally:
            _close_imap(imap)

        found: list[FoundReply] = []
        for m in messages:
            if m.sender == self.address or m.message_id in watch.known_ids:
                continue  # the club's own emails, or saved before
            if m.thread_id in threads:
                found.append(FoundReply(m, same_thread=True))
            elif m.thread_id in ignore:
                continue  # marked Not related
            elif is_from_company(m.sender, exact, domains) and (m.date is None or m.date >= since):
                found.append(FoundReply(m, same_thread=False))
        return found

    # --- helpers ---

    def _build(self, out: OutgoingEmail) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self.address
        msg["To"] = ", ".join(out.to)
        if out.cc:
            msg["Cc"] = ", ".join(out.cc)
        msg["Subject"] = out.subject
        msg["Date"] = format_datetime(datetime.now(UTC))
        msg["Message-ID"] = make_msgid(domain=domain_of(self.address))
        if out.in_reply_to:
            msg["In-Reply-To"] = out.in_reply_to
            refs = [r for r in out.references if r != out.in_reply_to] + [out.in_reply_to]
            msg["References"] = " ".join(refs)
        msg.set_content(full_text(out.body, out.signoff))
        if out.signoff is not None:  # FR-GML-09: HTML copy with the sign-off images inline
            msg.add_alternative(full_html(out.body, out.signoff), subtype="html")
            html_part = msg.get_payload()[1]
            for img in out.signoff.images:
                html_part.add_related(
                    img.data, "image", img.subtype, cid=f"<{img.cid}>", filename=img.filename
                )
        return msg

    def find_thread(self, message_id: str) -> str | None:
        """Gmail's thread ID of a sent email, or None if Gmail has not filed it."""
        if not message_id:
            return None
        imap = self._imap()
        try:
            query = _quote(f"rfc822msgid:{_bare_id(message_id)}")
            for attempt in range(FIND_SENT_TRIES):
                uids = self._search(imap, "X-GM-RAW", query)
                if uids:
                    found = self._fetch(imap, uids[-1:])
                    return found[0].thread_id if found else None
                if attempt + 1 < FIND_SENT_TRIES:
                    self._sleep(FIND_SENT_WAIT)
                    _call(imap.noop)  # let the server show new mail
            return None
        finally:
            _close_imap(imap)

    def _search(self, imap: imaplib.IMAP4, *criteria: str) -> list[bytes]:
        typ, data = _call(imap.uid, "SEARCH", *criteria)
        if typ != "OK" or not data or not data[0]:
            return []
        return data[0].split()

    def _already_known(
        self, imap: imaplib.IMAP4, uids: set[bytes], known: frozenset[str], ignore: set[str]
    ) -> set[bytes]:
        """The messages we do not need to download: saved before, sent by the club,
        or in an ignored thread.

        Reads only two header lines each, so a check every 15 minutes stays small even
        with large emails in the thread.
        """
        data = self._fetch_parts(
            imap,
            sorted(uids, key=int),
            "(UID X-GM-THRID BODY.PEEK[HEADER.FIELDS (MESSAGE-ID FROM)])",
        )
        skip = set()
        for i, part in enumerate(data):
            if not isinstance(part, tuple) or len(part) < 2:
                continue
            meta = part[0]
            if i + 1 < len(data) and isinstance(data[i + 1], bytes):
                meta += data[i + 1]
            uid = _UID.search(meta)
            head = email.message_from_bytes(part[1], policy=email.policy.default)
            ours = parseaddr(head["From"] or "")[1].lower() == self.address
            thread = _THRID.search(meta)
            ignored = thread is not None and thread.group(1).decode() in ignore
            if uid and (ours or ignored or (head["Message-ID"] or "").strip() in known):
                skip.add(uid.group(1))
        return skip

    def _fetch_parts(self, imap: imaplib.IMAP4, uids: list[bytes], what: str) -> list:
        out: list = []
        for i in range(0, len(uids), FETCH_AT_ONCE):
            some = b",".join(uids[i : i + FETCH_AT_ONCE]).decode()
            typ, data = _call(imap.uid, "FETCH", some, what)
            if typ != "OK":
                raise MailUnavailable("Gmail did not return the messages")
            out += data
        return out

    def _fetch(self, imap: imaplib.IMAP4, uids: list[bytes]) -> list[MailMessage]:
        data = self._fetch_parts(imap, uids, "(UID X-GM-THRID BODY.PEEK[])")
        messages = []
        for i, part in enumerate(data):
            if not isinstance(part, tuple) or len(part) < 2:
                continue
            # IMAP does not fix the attribute order: X-GM-THRID may come before the body
            # (in part[0]) or after it (in the closing bytes that follow).
            meta = part[0]
            if i + 1 < len(data) and isinstance(data[i + 1], bytes):
                meta += data[i + 1]
            thread = _THRID.search(meta)
            if not thread:
                log.warning("a fetched message had no thread ID; skipped")
                continue
            messages.append(_parse(part[1], thread.group(1).decode()))
        messages.sort(key=lambda m: m.date or datetime.min.replace(tzinfo=UTC))
        return messages


def _html_body(html: str) -> str:
    """The visible text. One pass over the text: a broken or hostile email must not hang
    the bot, so no search is repeated for a block that is never closed."""
    kept, pos, never_closed = [], 0, set()
    for start in _HIDDEN_START.finditer(html):
        tag = start.group(1).lower()
        if start.start() < pos or tag in never_closed:
            continue
        end = _HIDDEN_END[tag].search(html, start.end())
        if end is None:
            never_closed.add(tag)
            continue
        kept.append(html[pos : start.start()])
        pos = end.end()
    kept.append(html[pos:])
    return html_to_text(_HTML_BREAK.sub("\n", "".join(kept)))


def _parse(raw: bytes, thread_id: str) -> MailMessage:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    try:
        date = parsedate_to_datetime(msg["Date"]) if msg["Date"] else None
        if date is not None and date.tzinfo is None:
            date = date.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        date = None
    body_part = msg.get_body(preferencelist=("plain", "html"))
    try:
        body = body_part.get_content() if body_part is not None else ""
        if body_part is not None and body_part.get_content_type() == "text/html":
            body = _html_body(body[:MAX_HTML])
    except (LookupError, ValueError):
        body = ""
    refs = (msg["References"] or "").split()
    return MailMessage(
        message_id=(msg["Message-ID"] or "").strip(),
        thread_id=thread_id,
        sender=parseaddr(msg["From"] or "")[1].lower(),
        to=[a.lower() for _, a in getaddresses(msg.get_all("To", [])) if a],
        cc=[a.lower() for _, a in getaddresses(msg.get_all("Cc", [])) if a],
        subject=str(msg["Subject"] or ""),
        date=date,
        body=body,
        in_reply_to=(msg["In-Reply-To"] or "").strip() or None,
        references=refs,
    )


def _call(fn: Callable, *args, **kwargs):
    """Run one IMAP command; turn network failures into MailUnavailable."""
    try:
        return fn(*args, **kwargs)
    except (imaplib.IMAP4.abort, OSError) as err:
        raise MailUnavailable("Gmail's reading server broke off") from err
    except imaplib.IMAP4.error as err:
        raise MailError(f"Gmail refused an IMAP command: {err}") from err


def _close_smtp(smtp: smtplib.SMTP) -> None:
    try:
        smtp.quit()
    except (OSError, smtplib.SMTPException):
        pass


def _close_imap(imap: imaplib.IMAP4) -> None:
    try:
        imap.logout()
    except (OSError, imaplib.IMAP4.error):
        pass
