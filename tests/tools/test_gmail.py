"""Gmail backend over a fake SMTP + IMAP server (TR-17, FR-GML-01, 05, 06, 07)."""

from __future__ import annotations

import email
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

import pytest

from tests.fakes.fake_gmail import FakeGmail
from tools.gmail import MAX_HTML, GmailBackend, _html_body
from tools.mail import (
    MailAuthError,
    MailError,
    MailMaybeSent,
    MailUnavailable,
    OutgoingEmail,
    RecipientNotAllowed,
    ReplyWatch,
    reply_subject,
)

ME = "bot@gmail.com"
PASSWORD = "abcdefghijklmnop"


@pytest.fixture
def box() -> FakeGmail:
    return FakeGmail(address=ME, password=PASSWORD)


def backend(box: FakeGmail, password: str = PASSWORD, **kw) -> GmailBackend:
    return GmailBackend(
        ME, password, smtp_factory=box.smtp, imap_factory=box.imap, sleep=lambda s: None, **kw
    )


def first_email(to=("jane@acme.com",), cc=()) -> OutgoingEmail:
    return OutgoingEmail(to=list(to), cc=list(cc), subject="MLDA x Acme", body="Hi Jane")


# --- login (FR-GML-01, FR-GML-02) ---


def test_verify_login_checks_both_servers__FR_GML_01(box):
    assert backend(box).verify_login() == ME
    assert box.logins == ["smtp", "imap"]
    assert box.messages == []  # nothing sent


def test_wrong_password_is_auth_error__FR_GML_02(box):
    with pytest.raises(MailAuthError) as err:
        backend(box, password="wrong-password").verify_login()
    assert "wrong-password" not in str(err.value)


def test_imap_wrong_password_is_auth_error(box):
    b = backend(box)
    b._password = "bad"
    with pytest.raises(MailAuthError):
        b.get_thread("1")


def test_network_down_is_unavailable(box):
    box.smtp_down = True
    with pytest.raises(MailUnavailable):
        backend(box).verify_login()
    box.smtp_down, box.imap_down = False, True
    with pytest.raises(MailUnavailable):
        backend(box).verify_login()


def test_repr_hides_password(box):
    assert PASSWORD not in repr(backend(box))


# --- sending (FR-GML-06) ---


def test_send_returns_thread_id__FR_GML_06(box):
    sent = backend(box).send_email(first_email(cc=["tom@acme.com"]))
    stored = box.by_message_id(sent.message_id)
    assert sent.thread_id == str(stored.thread_id)
    raw = stored.raw.decode()
    assert "From: bot@gmail.com" in raw and "To: jane@acme.com" in raw and "Cc: tom@acme.com" in raw
    assert sent.message_id.endswith("@gmail.com>")


def test_send_waits_for_sent_copy(box):
    box.hide_sent_for = 2
    sent = backend(box).send_email(first_email())
    assert sent.thread_id is not None


def test_sent_but_thread_not_found_still_returns(box):
    box.hide_sent_for = 99
    sent = backend(box).send_email(first_email())
    assert sent.thread_id is None and sent.message_id  # the email did go out


def test_broken_send_not_found_is_maybe_sent__NFR_INT_01(box):
    """Connection broke and no sent copy exists: say 'may have been sent', never 'failed'."""
    box.sent_ok = False
    with pytest.raises(MailMaybeSent):
        backend(box).send_email(first_email())


def test_broken_after_accept_counts_as_sent(box):
    """Gmail accepted it, then the line dropped: report it as sent (no duplicate later)."""
    box.break_after_send = True
    sent = backend(box).send_email(first_email())
    assert sent.thread_id is not None
    assert len(box.messages) == 1


def test_partly_refused_send_reports_refused(box):
    box.refuse = ("nobody@acme.com",)
    sent = backend(box).send_email(first_email(to=["jane@acme.com", "nobody@acme.com"]))
    assert sent.refused == ["nobody@acme.com"] and sent.thread_id


def test_thread_lookup_crash_never_fails_a_sent_email(box, monkeypatch):
    b = backend(box)
    monkeypatch.setattr(b, "find_thread", lambda mid: (_ for _ in ()).throw(AttributeError("x")))
    sent = b.send_email(first_email())
    assert sent.thread_id is None and len(box.messages) == 1


def test_bad_header_is_mail_error(box):
    with pytest.raises(MailError):
        backend(box).send_email(OutgoingEmail(to=["jane@acme.com"], subject="a\nBcc: x@y.z", body="b"))
    assert box.messages == []


def test_temporary_smtp_login_problem_is_not_rejection__FR_GML_04(box):
    box.smtp_login_fail = (454, b"4.7.0 Temporary System Problem")
    with pytest.raises(MailUnavailable):
        backend(box).verify_login()


def test_temporary_imap_login_problem_is_not_rejection__FR_GML_04(box):
    box.imap_login_fail = b"[UNAVAILABLE] Too many simultaneous connections"
    with pytest.raises(MailUnavailable):
        backend(box).verify_login()


def test_fetch_attribute_order_does_not_matter(box):
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    box.body_first = True
    assert len(b.check_replies(_watch(first))) == 1


def test_send_needs_to_address(box):
    with pytest.raises(MailError):
        backend(box).send_email(OutgoingEmail(to=[], subject="x", body="y"))


def test_follow_up_stays_in_thread__FR_GML_06(box):
    b = backend(box)
    first = b.send_email(first_email())
    reply = box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    follow = b.send_email(
        OutgoingEmail(
            to=["jane@acme.com"],
            subject=reply_subject("Re: MLDA x Acme"),
            body="Thanks",
            in_reply_to=reply.message_id,
            references=[first.message_id],
        )
    )
    assert follow.thread_id == first.thread_id
    msg = email.message_from_bytes(box.by_message_id(follow.message_id).raw)
    assert msg["In-Reply-To"] == reply.message_id
    assert msg["References"].split() == [first.message_id, reply.message_id]
    assert msg["Subject"] == "Re: MLDA x Acme"


# --- test-address guard (FR-GML-05) ---


def test_guard_refuses_other_addresses__FR_GML_05(box):
    b = backend(box, test_recipients=("me2@gmail.com",))
    with pytest.raises(RecipientNotAllowed) as err:
        b.send_email(first_email(to=["me2@gmail.com"], cc=["jane@acme.com"]))
    assert err.value.addresses == ["jane@acme.com"]
    assert box.messages == [] and box.logins == []  # never reached Gmail


def test_guard_allows_listed_address_any_case__FR_GML_05(box):
    b = backend(box, test_recipients=("me2@gmail.com",))
    assert b.send_email(first_email(to=["Me2@Gmail.com"])).thread_id


def test_no_guard_when_list_empty__FR_GML_05(box):
    assert backend(box).send_email(first_email()).thread_id


# --- reading (FR-GML-06, FR-GML-07) ---


def test_get_thread_oldest_first(box):
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("jane@acme.com", "Re: MLDA x Acme", body="Sounds good",
                in_reply_to=first.message_id)
    thread = b.get_thread(first.thread_id)
    assert [m.sender for m in thread] == [ME, "jane@acme.com"]
    assert thread[1].body.strip() == "Sounds good"
    assert thread[1].thread_id == first.thread_id


def _watch(first, **kw) -> ReplyWatch:
    return ReplyWatch(
        threads=[first.thread_id],
        addresses=kw.pop("addresses", ["jane@acme.com"]),
        since=kw.pop("since", datetime.now(UTC) - timedelta(minutes=5)),
        **kw,
    )


def test_reply_in_same_thread__FR_GML_06(box):
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    [found] = b.check_replies(_watch(first))
    assert found.same_thread and found.label == "In the same thread"
    assert not box.flagged_seen


def test_colleague_new_email_is_separate__FR_GML_07(box):
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("tom@acme.com", "About MLDA")
    [found] = b.check_replies(_watch(first))
    assert not found.same_thread
    assert found.label == "Separate email (new thread)"
    assert found.message.thread_id != first.thread_id


def test_other_company_ignored__FR_GML_07(box):
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("someone@other.com", "Hello")
    box.deliver("news@acme.com.evil.io", "Phish")
    assert b.check_replies(_watch(first)) == []


def test_public_domain_needs_exact_address__FR_GML_07(box):
    b = backend(box)
    first = b.send_email(first_email(to=["jane.acme@gmail.com"]))
    box.deliver("stranger@gmail.com", "Hi")
    box.deliver("jane.acme@gmail.com", "Hi from Jane")
    found = b.check_replies(_watch(first, addresses=["jane.acme@gmail.com"]))
    assert [f.message.sender for f in found] == ["jane.acme@gmail.com"]


def test_mail_before_first_send_ignored__FR_GML_07(box):
    b = backend(box)
    old = box.deliver("tom@acme.com", "Old", date=datetime.now(UTC) - timedelta(days=3))
    first = b.send_email(first_email())
    found = b.check_replies(_watch(first))
    assert old.message_id not in [f.message.message_id for f in found]


def test_back_and_forth_between_threads__FR_GML_07(box):
    """They open a new thread, then answer in the original: both are found, labelled right."""
    b = backend(box)
    first = b.send_email(first_email())
    new = box.deliver("tom@acme.com", "About MLDA")
    [sep] = b.check_replies(_watch(first))
    assert not sep.same_thread
    box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    box.deliver("tom@acme.com", "Re: About MLDA", in_reply_to=new.message_id)
    watch = _watch(first)
    watch = ReplyWatch(threads=[first.thread_id, str(new.thread_id)], addresses=watch.addresses,
                       since=watch.since)
    found = b.check_replies(watch)
    assert len(found) == 3 and all(f.same_thread for f in found)


def test_not_related_thread_ignored__FR_GML_07(box):
    b = backend(box)
    first = b.send_email(first_email())
    news = box.deliver("news@acme.com", "Newsletter")
    assert b.check_replies(_watch(first, ignore_threads=[str(news.thread_id)])) == []


def test_own_messages_not_reported(box):
    b = backend(box)
    first = b.send_email(first_email())
    assert b.check_replies(_watch(first)) == []


def test_all_mail_found_by_flag_in_other_language():
    box = FakeGmail(address=ME, password=PASSWORD, folder_name="[Gmail]/Alle Nachrichten")
    b = backend(box)
    first = b.send_email(first_email())
    assert first.thread_id is not None


def test_reading_never_marks_mail_read__TR_17(box):
    """All Mail is opened read-only and bodies are fetched with BODY.PEEK."""
    b = backend(box)
    first = b.send_email(first_email())
    box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    seen = {}
    real_imap = box.imap

    def spy(*args, **kw):
        imap = real_imap(*args, **kw)
        real_select = imap.select

        def select(name, readonly=False):
            seen["readonly"] = readonly
            return real_select(name, readonly=readonly)

        imap.select = select
        return imap

    b._imap_factory = spy
    b.check_replies(_watch(first))
    b.get_thread(first.thread_id)
    assert seen["readonly"] is True
    assert not box.flagged_seen  # the fake fails any FETCH without BODY.PEEK


def test_known_messages_are_not_downloaded_again__TR_17(box):
    """Only headers are read for messages the bot already has: checks stay small."""
    b = backend(box)
    first = b.send_email(first_email())
    old = box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    new = box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    box.downloaded.clear()
    watch = _watch(first)
    found = b.check_replies(
        ReplyWatch(threads=watch.threads, addresses=watch.addresses, since=watch.since,
                   known_ids=frozenset({old.message_id}))
    )
    assert [f.message.message_id for f in found] == [new.message_id]
    assert box.downloaded == [new.uid]


def test_html_only_reply_is_read_as_text__FR_TRK_02(box):
    b = backend(box)
    first = b.send_email(first_email())
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = "jane@acme.com", ME, "Re: MLDA x Acme"
    msg["In-Reply-To"] = first.message_id
    msg.set_content(
        "<html><head><style>p{color:red}</style></head><body><p>Hi &amp; hello</p>"
        "<p>Second<br>line</p></body></html>",
        subtype="html",
    )
    box.store(msg)
    [found] = b.check_replies(_watch(first))
    assert found.message.body.split("\n") == ["Hi & hello", "Second", "line"]


def test_find_thread_of_a_sent_email__FR_GML_06(box):
    b = backend(box)
    first = b.send_email(first_email())
    assert b.find_thread(first.message_id) == first.thread_id
    assert b.find_thread("") is None


def test_ignored_thread_is_not_downloaded__FR_GML_07(box):
    b = backend(box)
    first = b.send_email(first_email())
    other = box.deliver("jane@acme.com", "Something else")
    box.downloaded.clear()
    watch = replace(_watch(first), ignore_threads=[str(other.thread_id)])
    assert b.check_replies(watch) == [] and box.downloaded == []


def test_many_messages_are_read_in_parts(box, monkeypatch):
    monkeypatch.setattr("tools.gmail.FETCH_AT_ONCE", 2)
    b = backend(box)
    first = b.send_email(first_email())
    for _ in range(5):
        box.deliver("jane@acme.com", "Re: MLDA x Acme", in_reply_to=first.message_id)
    assert len(b.check_replies(_watch(first))) == 5


@pytest.mark.parametrize(
    "html",
    ["<style " * 50_000, "<head>" * 50_000 + "x" * 500_000, "<script></style>" * 50_000,
     "<" * 300_000, "<!--" * 100_000, "<a " * 100_000, "</style " * 50_000, "<br " * 80_000],
)
def test_broken_html_does_not_hang(html):
    started = time.perf_counter()
    _html_body(html[:MAX_HTML])
    assert time.perf_counter() - started < 3
