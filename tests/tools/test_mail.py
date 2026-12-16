"""Mail layer: backend choice and shared rules (TR-18, FR-GML-05, FR-GML-07)."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from config import Config
from tools.gmail import GmailBackend
from tools.mail import (
    MailError,
    OutgoingEmail,
    RecipientNotAllowed,
    check_recipients,
    get_backend,
    is_from_company,
    reply_subject,
    watch_rules,
)


def make_cfg(provider: str = "gmail") -> Config:
    return Config(
        telegram_bot_token="1:T",
        anthropic_api_key="k",
        token_encryption_key=Fernet.generate_key().decode(),
        allowlist_telegram_ids=(1,),
        mail_provider=provider,
        gmail_address="bot@gmail.com",
        gmail_app_password="pw",
        gmail_test_recipients=("me2@gmail.com",),
        ms_client_id="c",
        ms_tenant_id="t",
    )


def test_gmail_backend_chosen__TR_18():
    backend = get_backend(make_cfg())
    assert isinstance(backend, GmailBackend)
    assert backend.address == "bot@gmail.com"
    assert backend.test_recipients == ("me2@gmail.com",)


def test_outlook_not_built_yet__TR_18():
    with pytest.raises(MailError, match="Stage 12"):
        get_backend(make_cfg("outlook"))


def test_watch_rules_public_domain_exact_only__FR_GML_07():
    exact, domains = watch_rules(["Jane@Acme.com", "x@gmail.com"])
    assert exact == {"jane@acme.com", "x@gmail.com"} and domains == {"acme.com"}
    assert is_from_company("tom@acme.com", exact, domains)
    assert not is_from_company("y@gmail.com", exact, domains)
    assert not is_from_company("a@sub.acme.com.evil.io", exact, domains)


def test_check_recipients_checks_cc__FR_GML_05():
    email = OutgoingEmail(to=["me2@gmail.com"], cc=["boss@acme.com"], subject="s", body="b")
    with pytest.raises(RecipientNotAllowed) as err:
        check_recipients(email, ["me2@gmail.com"])
    assert err.value.addresses == ["boss@acme.com"]
    check_recipients(email, [])  # empty list: no guard


def test_reply_subject():
    assert reply_subject("Hello") == "Re: Hello"
    assert reply_subject("RE: Hello") == "RE: Hello"
