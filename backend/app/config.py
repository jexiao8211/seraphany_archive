"""Application settings, read from the environment and backend/.env."""

import re
from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,  # a startup error must not print the database password
    )

    # Turns on demo payments, printed emails and the API docs. Never use it in production.
    debug: bool = False

    database_url: str
    # The address visitors type. Used in payment and email links, and to refuse other sites' requests.
    site_url: str = "http://localhost:5173"
    # The built website (frontend/dist). Unset in development, where Vite serves it.
    frontend_dir: Path | None = None

    upload_dir: Path = Path("uploads")

    # Payments: without a key, checkout is closed (or uses demo payments when DEBUG is on).
    stripe_secret_key: SecretStr | None = None
    stripe_webhook_secret: SecretStr | None = None

    # Email: without a host, mails are kept in the database and not sent.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str | None = None
    # Where the shop itself gets contact messages and problem reports.
    shop_email: str | None = None

    # The clean-up loop: expired reservations, refunds and emails. Off for one-off scripts and tests.
    run_maintenance: bool = True

    @field_validator("database_url")
    @classmethod
    def _known_name(cls, value: str) -> str:
        """Some hosts write postgres://, which SQLAlchemy doesn't know."""
        return re.sub(r"^postgres://", "postgresql://", value)

    @field_validator("site_url")
    @classmethod
    def _tidy_site_url(cls, value: str) -> str:
        value = value.strip().rstrip("/").lower()  # the way browsers send it
        if not re.fullmatch(r"https?://[^/?#\s]+", value):
            raise ValueError("SITE_URL must look like https://shop.example.com, without a path")
        return value

    @model_validator(mode="after")
    def _refuse_half_finished_setup(self) -> Self:
        """Stop at startup, not in the middle of someone's checkout."""
        if not self.debug and not self.site_url.startswith("https://"):
            raise ValueError("SITE_URL must be the shop's https:// address when DEBUG is off")
        if self.stripe_secret_key and not self.stripe_webhook_secret:
            raise ValueError("STRIPE_WEBHOOK_SECRET is needed with STRIPE_SECRET_KEY")
        if self.smtp_host and not self.mail_from:
            raise ValueError("MAIL_FROM is needed with SMTP_HOST")
        return self

    @property
    def secure_cookies(self) -> bool:
        return self.site_url.startswith("https://")


settings = Settings()
