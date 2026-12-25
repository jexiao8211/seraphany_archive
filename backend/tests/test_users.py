"""Accounts: signing up, logging in and out, passwords, limits, and the admin's list."""

import re
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from passlib.hash import pbkdf2_sha256

from app import ratelimit
from app.config import settings
from app.main import app
from app.models import Email, LoginSession, PasswordReset, User, utcnow

PASSWORD = "a long fake password"
NEW_PASSWORD = "another fake password"
JANE = {
    "email": "jane@example.com",
    "password": PASSWORD,
    "first_name": "Jane",
    "last_name": "Doe",
}


def browser(client, response) -> dict[str, str]:
    """The cookie a response gave, as headers, so that one test can be several browsers."""
    assert response.status_code < 300, response.text
    token = response.cookies["session"]
    client.cookies.clear()
    return {"Cookie": f"session={token}"}


@pytest.fixture
def jane(client):
    return browser(client, client.post("/auth/register", json=JANE))


def log_in(client, **changes):
    return client.post("/auth/login", json=JANE | changes)


def is_logged_in(client, headers) -> bool:
    return client.get("/auth/me", headers=headers).status_code == 200


# ---- Signing up and logging in ----


def test_signing_up_logs_in(client):
    response = client.post("/auth/register", json=JANE)
    assert response.status_code == 201
    assert "password" not in response.json() and response.json()["is_admin"] is False
    me = client.get("/auth/me", headers=browser(client, response)).json()
    assert me == response.json()
    assert (me["email"], me["first_name"], me["last_name"]) == ("jane@example.com", "Jane", "Doe")


def test_signing_up_cannot_make_an_admin(client):
    response = client.post("/auth/register", json=JANE | {"is_admin": True})
    assert response.json()["is_admin"] is False


@pytest.mark.parametrize("site, secure", [("http://localhost:5173", False), ("https://a.b", True)])
def test_the_cookie_is_out_of_reach_of_scripts_and_other_sites(client, monkeypatch, site, secure):
    monkeypatch.setattr(settings, "site_url", site)
    cookie = client.post("/auth/register", json=JANE).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert f"max-age={30 * 24 * 60 * 60};" in cookie
    assert ("secure" in cookie) is secure


def test_an_email_is_one_account_in_any_case(client):
    client.post("/auth/register", json=JANE | {"email": "Jane@Example.com"})
    assert client.post("/auth/register", json=JANE).status_code == 409
    assert log_in(client, email="JANE@example.com").status_code == 200


def test_accounts_from_before_emails_were_lowercased_still_work(client, db, jane):
    db.query(User).update({"email": "Jane@example.com"})
    db.commit()
    assert log_in(client).status_code == 200
    assert client.post("/auth/register", json=JANE).status_code == 409


def test_passwords_saved_by_the_first_version_still_work(client, db, jane):
    db.query(User).update({"password": pbkdf2_sha256.using(rounds=1000).hash("from long ago")})
    db.commit()
    assert log_in(client, password="from long ago").status_code == 200


@pytest.mark.parametrize(
    "change",
    [
        {"email": "nope"},
        {"password": "7 chars"},
        {"password": "x" * 101},
        {"first_name": "  "},
        {"last_name": "a\x00b"},
    ],
)
def test_incomplete_registrations_are_refused(client, change):
    assert client.post("/auth/register", json=JANE | change).status_code == 422


def test_a_failed_login_does_not_say_what_was_wrong(client, jane):
    wrong_password = log_in(client, password=NEW_PASSWORD)
    wrong_email = log_in(client, email="who@example.com")
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()
    assert "set-cookie" not in wrong_password.headers


# ---- Sessions ----


def test_logging_out_ends_only_this_session(client, jane):
    phone = browser(client, log_in(client))
    response = client.post("/auth/logout", headers=phone)
    assert response.status_code == 204 and 'session=""' in response.headers["set-cookie"]
    assert not is_logged_in(client, phone)  # even if someone kept the cookie
    assert is_logged_in(client, jane)
    assert client.post("/auth/logout").status_code == 204  # nothing to log out of


def test_a_stolen_session_table_is_useless(client, db, jane):
    stored = db.query(LoginSession).one().token_hash
    assert stored not in jane["Cookie"]
    assert not is_logged_in(client, {"Cookie": f"session={stored}"})


@pytest.mark.parametrize("headers", [{}, {"Cookie": "session="}, {"Cookie": "session=made-up"}])
def test_without_a_real_session_you_are_logged_out(client, jane, headers):
    assert client.get("/auth/me", headers=headers).status_code == 401


def set_session_end(db, **from_now) -> None:
    db.query(LoginSession).update({"expires_at": utcnow() + timedelta(**from_now)})
    db.commit()


def test_a_session_ends(client, db, jane):
    set_session_end(db, seconds=-1)
    assert not is_logged_in(client, jane)


def test_regular_visits_keep_a_session_going(client, db, jane):
    assert "set-cookie" not in client.get("/auth/me", headers=jane).headers  # nothing to renew yet
    set_session_end(db, days=5)
    response = client.get("/auth/me", headers=jane)
    assert browser(client, response) == jane
    db.expire_all()
    assert db.query(LoginSession).one().expires_at > utcnow() + timedelta(days=29)


# ---- Own details ----


def test_changing_your_name_changes_nothing_else(client, jane):
    before = client.get("/auth/me", headers=jane).json()
    body = {"first_name": " Janet ", "last_name": "Roe", "email": "x@y.com", "is_admin": True}
    response = client.put("/auth/me", json=body, headers=jane)
    assert response.json() == before | {"first_name": "Janet", "last_name": "Roe"}
    assert client.get("/auth/me", headers=jane).json() == response.json()
    assert client.put("/auth/me", json=body | {"last_name": ""}, headers=jane).status_code == 422
    assert client.put("/auth/me", json=body).status_code == 401


def test_changing_the_password_logs_out_other_browsers(client, jane):
    phone = browser(client, log_in(client))

    def change(current):
        body = {"current_password": current, "new_password": NEW_PASSWORD}
        return client.post("/auth/change-password", json=body, headers=jane)

    assert change("wrong").status_code == 400
    assert is_logged_in(client, phone)

    jane_after = browser(client, change(PASSWORD))
    assert is_logged_in(client, jane_after)
    assert not is_logged_in(client, phone)
    assert log_in(client).status_code == 401
    assert log_in(client, password=NEW_PASSWORD).status_code == 200


# ---- Forgotten passwords ----


@pytest.fixture
def ask_for_link(client, db):
    """Ask for a reset link and return the token in the newest mail."""

    def _ask(email="jane@example.com") -> str:
        assert client.post("/auth/forgot-password", json={"email": email}).status_code == 204
        db.expire_all()
        mail = db.query(Email).order_by(Email.id.desc()).first()
        assert mail.recipient == "jane@example.com"
        return re.search(rf"{settings.site_url}/reset-password#(\S+)", mail.body)[1]

    return _ask


def reset(client, token, password=NEW_PASSWORD) -> int:
    body = {"token": token, "password": password}
    return client.post("/auth/reset-password", json=body).status_code


def test_a_reset_link_works_once(client, jane, ask_for_link):
    token = ask_for_link("JANE@example.com")
    assert reset(client, token, "short") == 422  # does not use up the link
    assert reset(client, token) == 204
    assert not is_logged_in(client, jane)
    assert log_in(client).status_code == 401
    assert log_in(client, password=NEW_PASSWORD).status_code == 200
    assert reset(client, token, "a third fake password") == 400
    assert log_in(client, password=NEW_PASSWORD).status_code == 200


def test_a_reset_link_expires(client, db, jane, ask_for_link):
    token = ask_for_link()
    ends = db.query(PasswordReset).one().expires_at
    assert timedelta(minutes=59) < ends - utcnow() <= timedelta(hours=1)
    db.query(PasswordReset).update({"expires_at": utcnow() - timedelta(seconds=1)})
    db.commit()
    assert reset(client, token) == 400
    assert log_in(client).status_code == 200


def test_a_new_password_cancels_every_older_link(client, jane, ask_for_link):
    first, second = ask_for_link(), ask_for_link()
    assert reset(client, second) == 204
    assert reset(client, first) == 400


def test_asking_for_a_link_does_not_reveal_who_has_an_account(client, db, jane):
    known, unknown = (
        client.post("/auth/forgot-password", json={"email": email})
        for email in ("jane@example.com", "who@example.com")
    )
    assert (known.status_code, known.content) == (unknown.status_code, unknown.content)
    assert [mail.recipient for mail in db.query(Email)] == ["jane@example.com"]


@pytest.mark.parametrize("token", ["made-up", "", "\x00"])
def test_made_up_reset_links_are_refused(client, jane, token):
    assert reset(client, token) == 400


# ---- Limits ----


@pytest.fixture
def clock(monkeypatch):
    """A clock for the limits that only moves when told to."""
    now = SimpleNamespace(seconds=1_800_000_000)
    monkeypatch.setattr(ratelimit, "time", SimpleNamespace(time=lambda: now.seconds))
    return now


def test_too_many_logins_have_to_wait(client, clock, jane):
    for attempt in range(10):
        email = ("jane@example.com", "Jane@Example.com")[attempt % 2]
        assert log_in(client, email=email, password="wrong").status_code == 401
    refused = log_in(client)
    assert refused.status_code == 429 and 0 < int(refused.headers["retry-after"]) <= 15 * 60
    assert log_in(client, email="who@example.com").status_code == 401  # others can still try

    clock.seconds += int(refused.headers["retry-after"]) - 1
    assert log_in(client).status_code == 429
    clock.seconds += 1
    assert log_in(client).status_code == 200


def test_guesses_from_many_addresses_are_limited_too(client, clock, monkeypatch):
    monkeypatch.setattr("app.routers.auth.authenticate", lambda *_: None)  # hashing is slow

    def guess(number: int) -> int:
        visitor = TestClient(app, base_url="http://testserver/api", client=(f"10.0.0.{number}", 1))
        return visitor.post("/auth/login", json=JANE).status_code

    assert {guess(number) for number in range(100)} == {401}
    assert guess(100) == 429


@pytest.mark.parametrize("path, tries", [("login", 50), ("forgot-password", 10)])
def test_one_visitor_cannot_go_through_many_accounts(client, clock, monkeypatch, path, tries):
    monkeypatch.setattr("app.routers.auth.authenticate", lambda *_: None)  # hashing is slow

    def send(number: int, address: str) -> int:
        visitor = TestClient(app, base_url="http://testserver/api", client=(address, 1))
        body = {"email": f"{number}@example.com", "password": "guess"}
        return visitor.post(f"/auth/{path}", json=body).status_code

    # With IPv6 one visitor has a whole block of addresses.
    assert 429 not in {send(number, f"2001:db8::{number}") for number in range(tries)}
    assert send(tries, "2001:db8:0:0:ffff::1") == 429
    assert send(tries, "2001:db8:0:1::1") != 429
    # An IPv4 address written as IPv6 is not one of a block.
    assert 429 not in {send(number, f"::ffff:10.0.0.{number}") for number in range(tries + 1)}


@pytest.mark.parametrize(
    "path, body, tries",
    [
        ("register", JANE, 10),
        ("forgot-password", {"email": "who@example.com"}, 5),
        ("reset-password", {"token": "made-up", "password": PASSWORD}, 20),
        ("change-password", {"current_password": "wrong", "new_password": PASSWORD}, 10),
    ],
)
def test_other_forms_are_limited(client, clock, db, customer, path, body, tries):
    db.add(User(**JANE))  # so that signing up as Jane is quick to refuse
    db.commit()

    def send() -> int:
        return client.post(f"/auth/{path}", json=body, headers=customer).status_code

    assert 429 not in {send() for _ in range(tries)}
    assert send() == 429
    clock.seconds += 60 * 60
    assert send() != 429


# ---- The admin's list of accounts ----


def test_admins_can_see_and_promote_accounts(client, admin, customer):
    listing = client.get("/admin/users", headers=admin).json()
    assert listing["total"] == 2 and all("password" not in user for user in listing["items"])
    ids = {user["email"]: user["id"] for user in listing["items"]}

    def set_admin(user_id, is_admin, headers=admin):
        url = f"/admin/users/{user_id}/admin-status"
        return client.put(url, json={"is_admin": is_admin}, headers=headers)

    customer_id, admin_id = ids["customer@example.com"], ids["admin@example.com"]
    assert set_admin(customer_id, True, headers=customer).status_code == 403
    assert set_admin(customer_id, True, headers={}).status_code == 401
    assert client.get("/admin/users", headers=customer).status_code == 403

    assert set_admin(customer_id, True).json()["is_admin"] is True
    assert client.get("/admin/users", headers=customer).status_code == 200
    assert set_admin(customer_id, False).json()["is_admin"] is False
    assert client.get("/admin/users", headers=customer).status_code == 403

    # Someone must be left who can let others in.
    assert set_admin(admin_id, False).status_code == 400
    assert client.get("/admin/users", headers=admin).status_code == 200
    assert set_admin(999, True).status_code == 404


def test_searching_accounts(client, db, admin):
    for first, last, email in [("Ann", "Lee", "a_b@x.com"), ("Bo", "Annson", "acb@x.com")]:
        db.add(User(first_name=first, last_name=last, email=email, password=""))
    db.commit()

    def found(search):
        users = client.get("/admin/users", params={"search": search}, headers=admin).json()
        assert users["total"] == len(users["items"])
        return [user["first_name"] for user in users["items"]]

    assert found("ann") == ["Bo", "Ann"]  # newest first
    assert found(" ann lee ") == ["Ann"]
    assert found("ACB@") == ["Bo"]
    assert found("a_b") == ["Ann"]  # "_" is not a wildcard
    assert found("  ") == ["Bo", "Ann", "Test"]
    page = client.get("/admin/users?page=2&limit=2", headers=admin).json()
    assert (page["total"], [user["first_name"] for user in page["items"]]) == (3, ["Test"])
