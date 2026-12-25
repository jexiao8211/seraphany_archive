"""The clean-up loop."""

import threading
from datetime import timedelta

import pytest

from app import maintenance, storage
from app.models import Email, LoginSession, PasswordReset, RateLimit, utcnow


@pytest.fixture(autouse=True)
def photos(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "PRODUCTS_DIR", tmp_path / "products")
    storage.PRODUCTS_DIR.mkdir()


def left(db, column) -> set[str]:
    db.expire_all()
    return set(db.scalars(db.query(column).statement))


def add_records(db, name: str, expires_at) -> None:
    db.add(LoginSession(token_hash=name, user_id=1, expires_at=expires_at))
    db.add(PasswordReset(token_hash=name, user_id=1, expires_at=expires_at))
    db.add(RateLimit(key=name, count=1, expires_at=expires_at))
    db.commit()


def test_old_records_are_removed_and_current_ones_kept(db, session_factory):
    add_records(db, "old", utcnow() - timedelta(minutes=1))
    add_records(db, "current", utcnow() + timedelta(minutes=1))
    maintenance.run_once(session_factory)
    for column in (LoginSession.token_hash, PasswordReset.token_hash, RateLimit.key):
        assert left(db, column) == {"current"}


def test_mails_are_kept_for_a_month_and_failed_ones_until_someone_looks(db):
    for status, days in [
        ("SENT", 31),
        ("LOGGED", 31),
        ("SENT", 29),
        ("FAILED", 31),
        ("QUEUED", 31),
    ]:
        when = utcnow() - timedelta(days=days)
        subject = f"{status} {days}"
        db.add(Email(recipient="a@b.c", subject=subject, body="", status=status, created_at=when))
    db.commit()
    maintenance.delete_old_records(db)
    assert left(db, Email.subject) == {"SENT 29", "FAILED 31", "QUEUED 31"}


JOBS = [
    "ordering.release_expired",
    "ordering.send_refunds",
    "emails.send_queued",
    "delete_old_records",
    "storage.clean_up_images",
]


@pytest.mark.parametrize("broken", JOBS)
def test_one_failing_job_does_not_stop_the_others(monkeypatch, session_factory, broken):
    done = []
    for job in JOBS:

        def run(_, job=job):
            done.append(job)
            if job == broken:
                raise RuntimeError("on purpose")

        monkeypatch.setattr(f"app.maintenance.{job}", run)
    maintenance.run_once(session_factory)
    assert done == JOBS


def test_the_slow_jobs_run_once_an_hour(monkeypatch):
    stop, runs = threading.Event(), []

    def run_once(*, hourly):
        runs.append(hourly)
        if len(runs) == maintenance.RUNS_PER_HOUR + 1:
            stop.set()

    monkeypatch.setattr(maintenance, "run_once", run_once)
    monkeypatch.setattr(maintenance, "INTERVAL_SECONDS", 0)
    maintenance.run_forever(stop)
    assert runs == [True] + [False] * (maintenance.RUNS_PER_HOUR - 1) + [True]


def test_between_those_only_the_urgent_jobs_run(db, session_factory):
    add_records(db, "old", utcnow() - timedelta(minutes=1))
    db.add(Email(recipient="a@b.c", subject="Hello", body=""))
    db.commit()
    maintenance.run_once(session_factory, hourly=False)
    assert left(db, LoginSession.token_hash) == {"old"}
    assert left(db, Email.status) == {"LOGGED"}
