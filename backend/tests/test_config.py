import pytest
from pydantic import ValidationError

from app.config import Settings


def make(**overrides) -> Settings:
    values = {"database_url": "sqlite://", "secret_key": "a-private-key", "debug": False}
    return Settings(_env_file=None, **(values | overrides))


@pytest.mark.parametrize("key", ["", "your-secret-key-change-in-production"])
def test_refuses_to_start_without_a_private_secret(key):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        make(secret_key=key)
    assert make(secret_key=key, debug=True).secret_key


@pytest.mark.parametrize(
    "value",
    ["https://a.com, localhost:5173,b.com", '["https://a.com", "localhost:5173", "b.com"]'],
)
def test_cors_origins_from_environment(monkeypatch, value):
    monkeypatch.setenv("CORS_ORIGINS", value)
    assert make().cors_origins == ["https://a.com", "http://localhost:5173", "https://b.com"]
