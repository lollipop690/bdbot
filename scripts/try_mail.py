"""Live mail test for Keane (Stage 4): sends a REAL email from the Gmail in .env.

    python scripts/try_mail.py send <to-address>
        Shows the email, asks before sending, then prints its thread ID.

    python scripts/try_mail.py check <thread-id> <to-address> [hours]
        Prints new messages in that thread ("In the same thread") and separate emails
        from the same company domain or address ("Separate email (new thread)") from
        the last `hours` hours (default 24).

    python scripts/try_mail.py reply <thread-id> <to-address> [hours]
        Answers their latest message (in the thread or a separate email), in the thread
        of that latest message (FR-GML-08). Shows the email and asks before sending.

Never run by pytest. The app password is read from .env and never printed.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import ConfigError, load_config
from tools.mail import (
    MailAuthError,
    MailBackend,
    MailError,
    OutgoingEmail,
    ReplyWatch,
    get_backend,
    reply_subject,
)

USAGE = __doc__


def send(backend: MailBackend, to: str, ask=input) -> int:
    email = OutgoingEmail(
        to=[to],
        subject="BDBot test email",
        body="This is a test email from BDBot. Reply to it to test reply tracking.",
    )
    print(f"From:    {backend.address}\nTo:      {to}\nSubject: {email.subject}\n")
    if ask("Send this REAL email now? Type yes to send: ").strip().lower() != "yes":
        print("Not sent.")
        return 1
    sent = backend.send_email(email)
    print(f"Sent. Message ID: {sent.message_id}")
    if sent.thread_id:
        print(f"Thread ID: {sent.thread_id}")
        print(f"Next: reply to it, then run: python scripts/try_mail.py check {sent.thread_id} {to}")
    else:
        print("Gmail has not filed the sent copy yet; run check later with the thread ID from Gmail.")
    return 0


def check(backend: MailBackend, thread_id: str, address: str, hours: float = 24) -> int:
    watch = ReplyWatch(
        threads=[thread_id],
        addresses=[address],
        since=datetime.now(UTC) - timedelta(hours=hours),
    )
    found = backend.check_replies(watch)
    if not found:
        print("No replies or separate emails found yet.")
        return 0
    for f in found:
        when = f.message.date.isoformat(timespec="minutes") if f.message.date else "?"
        print(f"[{f.label}] {when}  from {f.message.sender}  thread {f.message.thread_id}")
        print(f"    Subject: {f.message.subject}")
    return 0


def reply(
    backend: MailBackend, thread_id: str, address: str, hours: float = 24, ask=input
) -> int:
    """Answer their latest message in its own thread (FR-GML-06, FR-GML-08)."""
    watch = ReplyWatch(
        threads=[thread_id],
        addresses=[address],
        since=datetime.now(UTC) - timedelta(hours=hours),
    )
    found = backend.check_replies(watch)
    if not found:
        print("Nothing to answer yet: no reply or separate email found.")
        return 1
    oldest = datetime.min.replace(tzinfo=UTC)
    # Latest by date; on a tie, the one Gmail filed later.
    latest = max(enumerate(found), key=lambda p: (p[1].message.date or oldest, p[0]))[1]
    target = latest.message
    # Every earlier message in that thread goes in References, so mail programs keep it
    # in the same conversation.
    references = [m.message_id for m in backend.get_thread(target.thread_id) if m.message_id]
    print(f"Answering their latest message [{latest.label}]")
    print(f"    from {target.sender}, subject: {target.subject}")
    text = ask("Reply text (Enter for a default test text): ").strip()
    email = OutgoingEmail(
        to=[target.sender],
        subject=reply_subject(target.subject),
        body=text or "Thanks for your reply. This is a BDBot test answer.",
        in_reply_to=target.message_id,
        references=references,
    )
    print(f"\nFrom:    {backend.address}\nTo:      {target.sender}\nSubject: {email.subject}")
    print(f"Thread:  {target.thread_id} (the thread of their latest message)\n")
    if ask("Send this REAL reply now? Type yes to send: ").strip().lower() != "yes":
        print("Not sent.")
        return 1
    sent = backend.send_email(email)
    print(f"Sent. Thread ID: {sent.thread_id or '(not filed yet)'}")
    if sent.thread_id and sent.thread_id != target.thread_id:
        print("Note: Gmail filed it in a different thread than expected.")
    return 0


def main(argv: list[str], ask=input) -> int:
    if len(argv) < 2 or argv[0] not in ("send", "check", "reply"):
        print(USAGE)
        return 2
    try:
        cfg = load_config()
        backend = get_backend(cfg)
        if argv[0] == "send":
            return send(backend, argv[1], ask)
        if len(argv) < 3:
            print(USAGE)
            return 2
        hours = float(argv[3]) if len(argv) > 3 else 24
        if argv[0] == "reply":
            return reply(backend, argv[1], argv[2], hours, ask)
        return check(backend, argv[1], argv[2], hours)
    except ConfigError as err:
        print(f"Settings problem: {err}")
    except MailAuthError:
        print("Gmail rejected the app password. Make a new one, put it in .env, try again.")
    except MailError as err:
        print(f"Mail problem: {err}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
