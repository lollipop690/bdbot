"""FR-GML-09: the sign-off is added by code, as HTML with inline images and as text."""

from __future__ import annotations

import email
import email.policy
import shutil

from tools.gmail import GmailBackend
from tools.mail import OutgoingEmail
from tools.signoff import SIGNOFF_DIR, body_html, full_text, load_signoff

ME = "me@gmail.com"


def test_keanes_signoff_loads_with_every_image_inline():
    s = load_signoff()
    assert s is not None
    assert "email_signoff_images/" not in s.html and "<!--" not in s.html
    assert len(s.images) == 7
    for img in s.images:
        assert f'src="cid:{img.cid}"' in s.html
        assert img.data[:4] == b"\x89PNG"
    assert s.text.splitlines()[0] == "Keane Phoon (Mr.)"
    assert "<" not in s.text and "Nanyang Technological University" in s.text


def test_missing_file_means_no_signoff(tmp_path):
    assert load_signoff(tmp_path) is None


def test_missing_image_keeps_its_src(tmp_path):
    shutil.copy(SIGNOFF_DIR / "email_signoff.html", tmp_path)
    s = load_signoff(tmp_path)
    assert s.images == () and "email_signoff_images/mlda-logo.png" in s.html


def test_body_html_escapes_and_keeps_paragraphs():
    out = body_html("Hi <Jane>,\n\nLine one\nline two\n\nBest regards,")
    assert out.count("<p ") == 3 and "&lt;Jane&gt;" in out and "Line one<br>line two" in out


def test_plain_text_without_signoff_is_the_body():
    assert full_text("Body", None) == "Body"


def test_gmail_sends_html_and_text_with_images_related__FR_GML_09():
    s = load_signoff()
    gm = GmailBackend(ME, "pw", smtp_factory=None, imap_factory=None, sleep=lambda x: None)
    out = OutgoingEmail(
        to=["jane@acme.com"], subject="Hi", body="Hi Jane,\n\nBest regards,", signoff=s
    )
    msg = email.message_from_bytes(gm._build(out).as_bytes(), policy=email.policy.default)
    assert msg.get_content_type() == "multipart/alternative"
    text = msg.get_body(("plain",)).get_content()
    assert text.startswith("Hi Jane,\n\nBest regards,\nKeane Phoon (Mr.)")
    related = msg.get_payload()[1]
    assert related.get_content_type() == "multipart/related"
    html = msg.get_body(("html",)).get_content()
    assert "Hi Jane," in html and "Keane Phoon" in html
    cids = {
        p["Content-ID"].strip("<>")
        for p in related.iter_parts()
        if p.get_content_maintype() == "image"
    }
    assert cids == {img.cid for img in s.images}


def test_gmail_without_signoff_stays_plain_text():
    gm = GmailBackend(ME, "pw", smtp_factory=None, imap_factory=None, sleep=lambda x: None)
    msg = gm._build(OutgoingEmail(to=["a@b.com"], subject="S", body="Plain"))
    assert msg.get_content_type() == "text/plain"
