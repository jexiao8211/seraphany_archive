"""Accounts, limits and lists, with two requests for the same thing at the same moment."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app import auth, ratelimit
from app.models import NewsletterSubscriber, PasswordReset, RateLimit, User


def codes(race) -> list[int]:
    return [race.first.status_code, race.second.status_code]


@pytest.fixture
def register(send):
    def _register(email: str, password: str = "first-password"):
        person = {"first_name": "Test", "last_name": "User"}
        return send("/auth/register", json={"email": email, "password": password} | person)

    return _register


def cookie(response) -> dict[str, str]:
    return {"Cookie": f"session={response.cookies['session']}"}


def test_one_address_registered_twice(register, meanwhile, db):
    race = meanwhile(
        lambda: register("alice@example.com"),
        lambda: register("Alice@Example.com"),
        after="INSERT INTO users",
    )
    assert codes(race) == [201, 409]
    assert race.second.json()["detail"] == "Email already registered"
    assert [user.email for user in db.query(User)] == ["alice@example.com"]


def test_addresses_that_differ_only_by_capitals_are_one(login, db):
    login("alice@example.com")
    db.add(User(email="Alice@example.com", first_name="A", last_name="B", password="x"))
    with pytest.raises(IntegrityError, match="ix_users_email_lower"):
        db.commit()


def test_a_reset_link_works_once(send, register, meanwhile, db):
    register("alice@example.com")
    token = auth.create_password_reset(db, db.query(User).one())
    db.commit()
    race = meanwhile(
        lambda: send("/auth/reset-password", json={"token": token, "password": "mine-now"}),
        lambda: send("/auth/reset-password", json={"token": token, "password": "no-mine-now"}),
        before="UPDATE users",
    )
    assert codes(race) == [204, 400]
    assert db.query(PasswordReset).count() == 0
    account = {"email": "alice@example.com", "password": "mine-now"}
    assert send("/auth/login", json=account).status_code == 200


def test_a_new_password_also_stops_a_login_that_is_under_way(send, register, meanwhile):
    """Someone who knows the old password must not stay logged in by being quick."""
    owner = cookie(register("alice@example.com", "old-password"))
    change = {"current_password": "old-password", "new_password": "new-password"}
    race = meanwhile(
        lambda: send(
            "/auth/login", json={"email": "alice@example.com", "password": "old-password"}
        ),
        lambda: send("/auth/change-password", owner, json=change),
        before="INSERT INTO login_sessions",
    )
    assert race.second.status_code == 204
    if race.first.status_code == 200:
        intruder = cookie(race.first)
        assert send("/auth/me", intruder, method="GET").status_code == 401


def test_a_password_that_was_just_replaced_cannot_change_it_again(send, register, meanwhile):
    """Or someone who knows the old one could lock the owner out by being quick."""
    owner = cookie(register("alice@example.com", "old-password"))
    race = meanwhile(
        *(
            lambda new=new: send(
                "/auth/change-password",
                owner,
                json={"current_password": "old-password", "new_password": new},
            )
            for new in ("owners-choice", "intruders-choice")
        ),
        before="UPDATE users",
    )
    assert (race.first.status_code, race.second.status_code) == (204, 400)


def test_two_admins_cannot_remove_each_other(send, login, meanwhile, db):
    """An admin can't remove themselves, which should mean that there is always one left."""
    alice = login("alice@example.com", is_admin=True)
    bob = login("bob@example.com", is_admin=True)
    ids = {user.email[0]: user.id for user in db.query(User)}
    db.commit()
    meanwhile(
        lambda: send(
            f"/admin/users/{ids['b']}/admin-status", alice, method="PUT", json={"is_admin": False}
        ),
        lambda: send(
            f"/admin/users/{ids['a']}/admin-status", bob, method="PUT", json={"is_admin": False}
        ),
        before="UPDATE users",
    )
    assert db.query(User).filter(User.is_admin).count() == 1


def test_every_try_counts(session_factory, together, monkeypatch, db):
    # Stop the clock, or the tries could fall in two windows.
    monkeypatch.setattr(ratelimit, "time", SimpleNamespace(time=lambda: 1_000_000))

    def attempt() -> bool:
        with session_factory() as db:
            try:
                ratelimit.limit(db, "login", "alice", tries=7, minutes=15)
            except HTTPException:
                return False
            return True

    assert sum(together(*[attempt] * 10)) == 7
    assert db.query(RateLimit).one().count == 10


def test_signing_up_twice_for_the_newsletter(send, meanwhile, db):
    race = meanwhile(
        lambda: send("/newsletter", json={"email": "alice@example.com"}),
        lambda: send("/newsletter", json={"email": "Alice@example.com"}),
        after="INSERT INTO newsletter_subscribers",
    )
    assert codes(race) == [204, 204]
    assert db.query(NewsletterSubscriber).count() == 1


def test_two_tax_rates_for_one_place(send, admin, meanwhile):
    def add():
        return send("/admin/tax-rates", admin, json={"country": "US", "state": "NY", "percent": 8})

    assert codes(meanwhile(add, add, after="INSERT INTO tax_rates")) == [201, 409]
