import pytest
from cryptography.fernet import Fernet

from config import Config, ConfigError, load_config

KEY = Fernet.generate_key().decode()


def base_env(**changes: str) -> dict[str, str]:
    env = {
        "TELEGRAM_BOT_TOKEN": "123:fake-telegram-token",
        "ANTHROPIC_API_KEY": "sk-fake-anthropic",
        "TOKEN_ENCRYPTION_KEY": KEY,
        "ALLOWLIST_TELEGRAM_IDS": "111, 222",
        "MAIL_PROVIDER": "gmail",
        "GMAIL_ADDRESS": "Bot@Gmail.com",
        "GMAIL_APP_PASSWORD": "abcd efgh ijkl mnop",
    }
    env.update(changes)
    return env


def test_loads_full_config__NFR_SEC_01():
    cfg = load_config(base_env())
    assert cfg.telegram_bot_token == "123:fake-telegram-token"
    assert cfg.allowlist_telegram_ids == (111, 222)
    assert cfg.owner_chat_id == 111
    assert cfg.mail_provider == "gmail"
    assert cfg.ms_client_id is None


def test_defaults_for_optional_settings__TR_04():
    cfg = load_config(base_env())
    assert cfg.model_provider == "claude"
    assert cfg.model_main == "claude-sonnet-5-5"
    assert cfg.model_fast == "claude-haiku-5-5"
    assert cfg.agent_max_turns == 20
    assert cfg.reply_check_seconds == 900
    assert cfg.log_level == "INFO"


def test_optional_settings_override_defaults():
    cfg = load_config(
        base_env(MODEL_MAIN="m1", MODEL_FAST="m2", AGENT_MAX_TURNS="5", REPLY_CHECK_SECONDS="60",
                 LOG_LEVEL="debug")
    )
    assert (cfg.model_main, cfg.model_fast) == ("m1", "m2")
    assert (cfg.agent_max_turns, cfg.reply_check_seconds) == (5, 60)
    assert cfg.log_level == "DEBUG"


def test_lists_every_missing_value_without_printing_secrets():
    env = base_env(TELEGRAM_BOT_TOKEN="", ANTHROPIC_API_KEY="  ")
    with pytest.raises(ConfigError) as err:
        load_config(env)
    msg = str(err.value)
    assert "TELEGRAM_BOT_TOKEN" in msg and "ANTHROPIC_API_KEY" in msg
    assert "Copy .env.example to .env" in msg
    assert "abcd" not in msg


def test_gmail_needs_gmail_settings():
    env = base_env()
    del env["GMAIL_APP_PASSWORD"]
    with pytest.raises(ConfigError, match="GMAIL_APP_PASSWORD"):
        load_config(env)


def test_gmail_settings_cleaned__TR_17():
    cfg = load_config(base_env())
    assert cfg.gmail_address == "bot@gmail.com"
    assert cfg.gmail_app_password == "abcdefghijklmnop"
    assert cfg.gmail_test_recipients == ()


def test_app_password_is_secret__NFR_SEC_05():
    cfg = load_config(base_env())
    assert "abcdefghijklmnop" in cfg.secret_values()
    assert "abcdefghijklmnop" not in repr(cfg)


def test_gmail_address_must_be_email():
    with pytest.raises(ConfigError, match="GMAIL_ADDRESS"):
        load_config(base_env(GMAIL_ADDRESS="not-an-email"))


def test_test_recipients_parsed__FR_GML_05():
    cfg = load_config(base_env(GMAIL_TEST_RECIPIENTS=" Me@Gmail.com, other@gmail.com ,me@gmail.com"))
    assert cfg.gmail_test_recipients == ("me@gmail.com", "other@gmail.com")


def test_test_recipients_rejects_bad_address__FR_GML_05():
    with pytest.raises(ConfigError, match="not-an-address"):
        load_config(base_env(GMAIL_TEST_RECIPIENTS="me@gmail.com, not-an-address"))


def test_outlook_needs_ms_settings_not_gmail():
    env = base_env(MAIL_PROVIDER="outlook")
    del env["GMAIL_ADDRESS"], env["GMAIL_APP_PASSWORD"]
    with pytest.raises(ConfigError, match="MS_CLIENT_ID, MS_TENANT_ID"):
        load_config(env)
    cfg = load_config({**env, "MS_CLIENT_ID": "cid", "MS_TENANT_ID": "tid"})
    assert cfg.mail_provider == "outlook"


def test_unknown_mail_provider():
    with pytest.raises(ConfigError, match="MAIL_PROVIDER must be one of"):
        load_config(base_env(MAIL_PROVIDER="yahoo"))


def test_bad_allowlist__FR_ACC_01():
    with pytest.raises(ConfigError, match="numbers"):
        load_config(base_env(ALLOWLIST_TELEGRAM_IDS="111,abc"))
    with pytest.raises(ConfigError, match="at least one"):
        load_config(base_env(ALLOWLIST_TELEGRAM_IDS=" , "))
    with pytest.raises(ConfigError, match="not group IDs"):
        load_config(base_env(ALLOWLIST_TELEGRAM_IDS="111,-100222"))
    assert load_config(base_env(ALLOWLIST_TELEGRAM_IDS="111,222,111")).allowlist_telegram_ids == (
        111,
        222,
    )


def test_bad_encryption_key():
    with pytest.raises(ConfigError, match="TOKEN_ENCRYPTION_KEY is not a valid key"):
        load_config(base_env(TOKEN_ENCRYPTION_KEY="not-a-key"))


@pytest.mark.parametrize(
    "name, value, match",
    [
        ("AGENT_MAX_TURNS", "ten", "whole number"),
        ("REPLY_CHECK_SECONDS", "0", "more than 0"),
        ("MODEL_PROVIDER", "other", "MODEL_PROVIDER must be one of"),
        ("LOG_LEVEL", "LOUD", "LOG_LEVEL must be one of"),
    ],
)
def test_bad_optional_values(name, value, match):
    with pytest.raises(ConfigError, match=match):
        load_config(base_env(**{name: value}))


def test_repr_hides_secrets__NFR_SEC_01():
    cfg = load_config(base_env())
    text = repr(cfg)
    for secret in cfg.secret_values():
        assert secret not in text


def test_reads_env_file(tmp_path, monkeypatch):
    for name in base_env():
        # setenv first so monkeypatch removes what load_dotenv adds after the test
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    lines = [f"{k}={v}" for k, v in base_env().items()]
    env_file = tmp_path / ".env"
    env_file.write_text("\n".join(lines))
    cfg = load_config(env_file=env_file)
    assert isinstance(cfg, Config)
    assert cfg.owner_chat_id == 111


def test_voyage_key_is_optional_and_secret__FR_KB_04_NFR_SEC_01():
    cfg = load_config(base_env())
    assert cfg.voyage_api_key is None and cfg.voyage_model == "voyage-4"
    cfg = load_config(base_env(VOYAGE_API_KEY=" vk-1 ", VOYAGE_MODEL="voyage-4-lite"))
    assert cfg.voyage_api_key == "vk-1" and cfg.voyage_model == "voyage-4-lite"
    assert "vk-1" in cfg.secret_values() and "vk-1" not in repr(cfg)
