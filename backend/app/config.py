"""Application settings, read from the environment and backend/.env."""

import json
from pathlib import Path
from typing import Annotated, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

# The example files use "your-..." placeholders, which anyone can read on GitHub.
PLACEHOLDER_PREFIX = "your-"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # a startup error must not print the database password
    )

    app_name: str = "Seraphany Archive API"
    app_version: str = "1.0.0"
    debug: bool = False

    database_url: str
    secret_key: str = ""
    access_token_expire_minutes: int = 30

    # Comma-separated or a JSON array. NoDecode stops pydantic insisting on JSON.
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    upload_dir: Path = Path("uploads")
    max_file_size: int = 5 * 1024 * 1024

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            value = json.loads(value) if value.strip().startswith("[") else value.split(",")
        return [_with_scheme(origin.strip()) for origin in value if origin.strip()]

    @model_validator(mode="after")
    def _require_private_secret(self) -> Self:
        """Refuse to run with a signing key that anyone could guess, except in DEBUG."""
        if not self.debug and (
            not self.secret_key or self.secret_key.lower().startswith(PLACEHOLDER_PREFIX)
        ):
            raise ValueError(
                "SECRET_KEY is missing or is a published placeholder. Generate one with "
                '`python -c "import secrets; print(secrets.token_urlsafe(48))"`.'
            )
        self.secret_key = self.secret_key or "debug-only-secret-key-not-for-production"
        return self


def _with_scheme(origin: str) -> str:
    """Browsers always send a scheme in Origin, so add one if the setting omits it."""
    if origin.startswith(("http://", "https://")):
        return origin
    is_local = origin.startswith(("localhost", "127.0.0.1"))
    return f"{'http' if is_local else 'https'}://{origin}"


settings = Settings()
