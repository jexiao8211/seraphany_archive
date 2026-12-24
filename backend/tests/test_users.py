import time

import jwt
import pytest

from app.config import settings
from app.models import User

NEW_USER = {
    "email": "jane@example.com",
    "password": "long-enough",
    "first_name": "Jane",
    "last_name": "Doe",
}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_me(client):
    registered = client.post("/auth/register", json=NEW_USER)
    assert registered.status_code == 201
    assert "password" not in registered.json()
    assert registered.json()["is_admin"] is False

    token = client.post("/auth/login", json=NEW_USER).json()["access_token"]
    assert client.get("/auth/me", headers=bearer(token)).json() == registered.json()
    assert client.post("/auth/logout", headers=bearer(token)).status_code == 200


def test_registering_cannot_grant_admin(client):
    response = client.post("/auth/register", json=NEW_USER | {"is_admin": True})
    assert response.json()["is_admin"] is False


def test_email_is_unique_and_ignores_case(client):
    client.post("/auth/register", json=NEW_USER | {"email": "Jane@Example.com"})
    assert client.post("/auth/register", json=NEW_USER).status_code == 400
    assert (
        client.post("/auth/login", json=NEW_USER | {"email": "JANE@example.com"}).status_code == 200
    )


def test_accounts_from_before_emails_were_lowercased_still_log_in(client, db):
    client.post("/auth/register", json=NEW_USER)
    user = db.query(User).one()
    user.email = "Jane@example.com"
    db.commit()
    assert client.post("/auth/login", json=NEW_USER).status_code == 200


@pytest.mark.parametrize("change", [{"email": "nope"}, {"password": "1234567"}, {"first_name": ""}])
def test_invalid_registration_is_rejected(client, change):
    assert client.post("/auth/register", json=NEW_USER | change).status_code == 422


@pytest.mark.parametrize("change", [{"password": "wrong-password"}, {"email": "who@example.com"}])
def test_bad_credentials(client, change):
    client.post("/auth/register", json=NEW_USER)
    assert client.post("/auth/login", json=NEW_USER | change).status_code == 401


def test_refresh_returns_a_working_token(client, customer):
    old = customer["Authorization"].removeprefix("Bearer ")
    response = client.post("/auth/refresh", json={"refresh_token": old})
    assert (
        client.get("/auth/me", headers=bearer(response.json()["access_token"])).status_code == 200
    )


def in_an_hour() -> int:
    return int(time.time()) + 3600


@pytest.mark.parametrize(
    "claims, key",
    [
        ({"sub": "1", "exp": in_an_hour()}, "some-other-secret-key-of-enough-length"),
        ({"sub": "1", "exp": 1}, settings.secret_key),
        ({"sub": "1"}, settings.secret_key),
        ({"exp": in_an_hour()}, settings.secret_key),
        ({"sub": "abc", "exp": in_an_hour()}, settings.secret_key),
        ({"sub": "999", "exp": in_an_hour()}, settings.secret_key),
    ],
    ids=["forged", "expired", "no-expiry", "no-user", "bad-user", "deleted-user"],
)
def test_bad_tokens_are_rejected(client, customer, claims, key):
    token = jwt.encode(claims, key, "HS256")
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": token}).status_code == 401


def test_requests_without_a_token_are_rejected(client):
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/logout").status_code == 401


def test_admin_user_management(client, admin, customer):
    assert client.get("/admin/users", headers=customer).status_code == 403
    listing = client.get("/admin/users", headers=admin).json()
    assert listing["total"] == 2
    assert all("password" not in user for user in listing["items"])

    ids = {user["email"]: user["id"] for user in listing["items"]}
    url = "/admin/users/{}/admin-status".format
    promote, demote = {"is_admin": True}, {"is_admin": False}
    assert client.put(url(1), json=promote, headers=customer).status_code == 403
    assert client.put(url(ids["customer@example.com"]), json=promote, headers=admin).json()[
        "is_admin"
    ]
    assert client.put(url(ids["admin@example.com"]), json=demote, headers=admin).status_code == 400
    assert client.put(url(999), json=promote, headers=admin).status_code == 404
