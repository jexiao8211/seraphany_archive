"""Rules for the settings, checked when the app starts."""

import pytest
from pydantic import ValidationError

from app.config import Settings


def make(**overrides) -> Settings:
    values = {"database_url": "sqlite://", "site_url": "https://shop.example", "debug": False}
    # Nothing may come from this computer's own settings.
    unset = dict.fromkeys(
        ("stripe_secret_key", "stripe_webhook_secret", "smtp_host", "mail_from", "frontend_dir")
    )
    return Settings(_env_file=None, **(values | unset | overrides))


def test_a_production_shop_needs_https():
    with pytest.raises(ValidationError, match="https://"):
        make(site_url="http://shop.example")
    assert make().secure_cookies
    assert not make(site_url="http://localhost:5173", debug=True).secure_cookies


@pytest.mark.parametrize("address", ["shop.example", "", "ftp://shop.example"])
def test_site_url_must_be_a_web_address(address):
    with pytest.raises(ValidationError, match="SITE_URL"):
        make(site_url=address, debug=True)


@pytest.mark.parametrize(
    "written",
    [
        "https://shop.example/",
        " https://shop.example ",
        # Browsers write the address in small letters, and it is compared with theirs.
        "https://Shop.Example",
    ],
)
def test_site_url_is_tidied(written):
    assert make(site_url=written).site_url == "https://shop.example"


def test_stripe_needs_both_of_its_secrets():
    with pytest.raises(ValidationError, match="STRIPE_WEBHOOK_SECRET"):
        make(stripe_secret_key="sk_fake")
    assert make(stripe_secret_key="sk_fake", stripe_webhook_secret="whsec_test").stripe_secret_key


def test_sending_mail_needs_a_sender():
    with pytest.raises(ValidationError, match="MAIL_FROM"):
        make(smtp_host="mail.example")
    assert make(smtp_host="mail.example", mail_from="shop@shop.example").smtp_host


def test_unknown_mail_security_is_refused():
    with pytest.raises(ValidationError, match="smtp_security"):
        make(smtp_security="tls")


def test_a_database_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None, debug=True)


def test_an_empty_setting_counts_as_not_set(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_PORT", "")
    settings = Settings(_env_file=None, database_url="sqlite://", debug=True)
    assert (settings.smtp_host, settings.smtp_port) == (None, 587)


def test_secrets_are_not_printed():
    with pytest.raises(ValidationError) as error:  # the database address on the wrong line
        make(site_url="postgresql://shop:fake-password@db/shop")
    assert "SITE_URL" in str(error.value) and "fake-password" not in str(error.value)
    settings = make(stripe_secret_key="sk_fake", stripe_webhook_secret="whsec_test")
    assert "sk_fake" not in repr(settings) and "whsec_test" not in repr(settings)


def test_the_older_name_for_postgresql_works():
    """Some hosts give out addresses like this."""
    address = "postgres://shop@db.example/shop"
    assert make(database_url=address).database_url == "postgresql://shop@db.example/shop"
