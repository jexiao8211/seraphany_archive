"""Fixtures for tests of things that happen at the same moment.

SQLite does one thing at a time, so these need a real PostgreSQL, for example:
    TEST_POSTGRES_URL=postgresql://user:password@localhost/test_shop pytest tests/postgres
Everything in that database is deleted. Its name must start with "test" or "race".
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import timedelta
from functools import wraps
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, event, make_url, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.main import app
from app.models import Base, Email, Order, OrderStatus, Product, utcnow
from app.payments import (
    CURRENCY,
    PAYMENT_WINDOW,
    PaymentSession,
    RefundResult,
    UnknownSessionError,
    to_cents,
)

from ..conftest import ADDRESS

BACKEND = Path(__file__).resolve().parents[2]
PATIENCE = 10  # seconds before a thread counts as stuck

# ---- The database ----


@pytest.hookimpl(tryfirst=True)  # before pytest-xdist reads the groups
def pytest_collection_modifyitems(items):
    """These tests empty one shared database, so they must never run at the same time."""
    for item in items:
        if Path(__file__).parent in item.path.parents:
            item.add_marker(pytest.mark.xdist_group("postgres"))


def refuse_real_databases(url: str) -> None:
    name = make_url(url).database or ""
    if not name.startswith(("test", "race")):
        pytest.fail(f'These tests empty the database, so "{name}" must start with "test" or "race"')


def alembic(url: str, *command: str) -> None:
    run = subprocess.run(
        [sys.executable, "-m", "alembic", *command],
        cwd=BACKEND,
        env=os.environ | {"DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr


@pytest.fixture(scope="session")
def postgres_url() -> str:
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("TEST_POSTGRES_URL is not set")
    refuse_real_databases(url)
    return url


@pytest.fixture(scope="session")
def engine(postgres_url):
    # A forgotten lock must fail a test, not hang it.
    limits = f"-c lock_timeout={PATIENCE}s -c statement_timeout={PATIENCE}s"
    engine = create_engine(postgres_url, pool_size=30, connect_args={"options": limits})
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    alembic(postgres_url, "upgrade", "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    """Replaces the SQLite one, so the usual fixtures (client, login, ...) use PostgreSQL too."""
    # The free shipping rate comes from the migration and stays.
    tables = ", ".join(name for name in Base.metadata.tables if name != "shipping_rates")
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    return sessionmaker(engine, autoflush=False)  # the same settings as app.database


# ---- Doing things at the same moment ----


@pytest.fixture
def together():
    """together(job, job, ...) starts all jobs at once and returns their results."""

    def _together(*jobs):
        barrier = threading.Barrier(len(jobs))

        def start(job):
            barrier.wait(PATIENCE)
            return job()

        with ThreadPoolExecutor(len(jobs)) as pool:
            return [future.result(3 * PATIENCE) for future in [pool.submit(start, j) for j in jobs]]

    return _together


@dataclass
class Race:
    first: Any
    second: Any
    second_waited: bool


@pytest.fixture
def meanwhile(engine):
    """Force the worst timing: run second() while first() is halfway.

    first() stops just before (or just after) it runs an SQL statement that starts with the given
    words. So before="UPDATE orders" means it has read and locked the order but not changed it, and
    after="UPDATE orders" means it has changed it but not committed. It goes on once second() is
    done, or is waiting for a lock.
    """

    def must_wait(job: Future) -> bool:
        waiting = text(
            "SELECT count(*) FROM pg_stat_activity"
            " WHERE datname = current_database() AND wait_event_type = 'Lock'"
        )
        deadline = time.monotonic() + PATIENCE
        while not job.done():
            assert time.monotonic() < deadline, "second() neither finished nor waited for a lock"
            with engine.connect() as connection:
                if connection.scalar(waiting):
                    return True
        return False

    def _meanwhile(first, second, *, before: str = "", after: str = "") -> Race:
        reached, resume = threading.Event(), threading.Event()
        moment = "before_cursor_execute" if before else "after_cursor_execute"

        def stop(connection, cursor, statement, *_):
            if not reached.is_set() and statement.startswith(before or after):
                reached.set()
                resume.wait(2 * PATIENCE)

        event.listen(engine, moment, stop)
        try:
            with ThreadPoolExecutor(2) as pool:
                try:
                    one = pool.submit(first)
                    while not reached.wait(0.01):
                        assert not one.done(), f"first() never got there: {one.result()}"
                    two = pool.submit(second)
                    waited = must_wait(two)
                finally:
                    resume.set()
                return Race(one.result(2 * PATIENCE), two.result(2 * PATIENCE), waited)
        finally:
            event.remove(engine, moment, stop)

    return _meanwhile


@pytest.fixture
def send(client):
    """send("/orders", headers, json=...) posts from a browser of its own, so threads share nothing."""

    def _send(url, headers=None, *, method="POST", **kwargs):
        browser = TestClient(app, base_url=client.base_url, raise_server_exceptions=False)
        return browser.request(method, url, headers=headers, **kwargs)

    return _send


# ---- Orders ----


def order_body(*lines, total: int, key: str | None = None) -> dict:
    """What the checkout page sends. The products in these tests cost 100 and shipping is free."""
    return {
        "items": [{"product_id": product_id, "quantity": number} for product_id, number in lines],
        "shipping_address": ADDRESS,
        "shipping_rate_id": 1,
        "expected_total": total,
        "checkout_key": key or str(uuid.uuid4()),
    }


@pytest.fixture
def buy(send):
    """buy(headers, product_id, ...) orders one of each and returns the order's id."""

    def _buy(headers, *product_ids) -> int:
        body = order_body(*((i, 1) for i in product_ids), total=100 * len(product_ids))
        response = send("/orders", headers, json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return _buy


@pytest.fixture
def subjects(session_factory):
    """The subjects of all mails so far, sorted."""

    def _subjects() -> list[str]:
        with session_factory() as db:
            return sorted(mail.subject for mail in db.query(Email))

    return _subjects


@pytest.fixture
def expire(session_factory):
    def _expire(order_id: int) -> None:
        with session_factory() as db:
            db.get(Order, order_id).expires_at = utcnow() - timedelta(seconds=1)
            db.commit()

    return _expire


# ---- A payment company ----


def _call(method):
    """Lets a test do something just before, or just after, the bank deals with a call."""

    @wraps(method)
    def wrapped(self, *args):
        self.on_every_call()
        self.before.pop(method.__name__, _nothing)()
        with self.lock:
            result = method(self, *args)
        self.after.pop(method.__name__, _nothing)()
        return result

    return wrapped


def _nothing() -> None:
    pass


class Bank:
    """Stands in for Stripe. Unlike the demo payments it remembers what was opened, paid and refunded."""

    name = "stripe"

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sessions: dict[str, PaymentSession] = {}
        self.refunds: dict[str, RefundResult] = {}  # by key
        self.given_back: dict[str, int] = {}  # cents, by refund id
        self.asked: list[str] = []  # the key of every refund request
        self.refund_state = "succeeded"
        self.before: dict[str, Any] = {}
        self.after: dict[str, Any] = {}
        self.on_every_call = _nothing

    # What the shop calls.

    @_call
    def open_session(self, order):
        assert order.items and order.user.email  # the real payment page shows them
        session_id = f"session-{len(self.sessions) + 1}"
        self.sessions[session_id] = PaymentSession(
            provider=self.name,
            id=session_id,
            reference=order.checkout_key,
            status="open",
            is_paid=False,
            amount=to_cents(order.total_amount),
            currency=CURRENCY,
            payment_ref=None,
            url=f"https://bank.test/{session_id}",
            expires_at=utcnow() + PAYMENT_WINDOW,
        )
        return self.sessions[session_id]

    @_call
    def get_session(self, session_id):
        if session_id not in self.sessions:
            raise UnknownSessionError(session_id)
        return self.sessions[session_id]

    @_call
    def close_session(self, session_id):
        if self.sessions[session_id].status == "open":
            self._change(session_id, status="expired", url=None)
        return self.sessions[session_id]

    @_call
    def find_session(self, payment_ref):
        return next((s for s in self.sessions.values() if s.payment_ref == payment_ref), None)

    @_call
    def refund(self, payment_ref, key):
        self.asked.append(key)
        if key not in self.refunds:
            paid = next(s.amount for s in self.sessions.values() if s.payment_ref == payment_ref)
            refund = RefundResult(f"re-{key}", payment_ref, self.refund_state)
            self.given_back[refund.id] = paid - self._total_given_back(payment_ref)
            self.refunds[key] = refund
        return self.refunds[key]

    @_call
    def get_refund(self, refund_id):
        refund = next(refund for refund in self.refunds.values() if refund.id == refund_id)
        return replace(refund, total=self._total_given_back(refund.payment_ref))

    # What happens at the bank.

    def _total_given_back(self, payment_ref: str) -> int:
        return sum(
            self.given_back[refund.id]
            for refund in self.refunds.values()
            if refund.payment_ref == payment_ref and refund.state != "failed"
        )

    def _change(self, session_id, **changes):
        self.sessions[session_id] = replace(self.sessions[session_id], **changes)

    def pay(self, session_id: str, *, though_closed: bool = False) -> None:
        """The customer pays, unless the page was closed."""
        with self.lock:
            if self.sessions[session_id].status == "open" or though_closed:
                self._change(
                    session_id, status="complete", is_paid=True, payment_ref=f"pi-{session_id}"
                )

    def finish_refunds(self) -> None:
        with self.lock:
            for key, refund in self.refunds.items():
                self.refunds[key] = replace(refund, state="succeeded")

    def open_sessions(self) -> list[str]:
        return [session.id for session in self.sessions.values() if session.status == "open"]

    def kept(self, reference: str) -> int:
        """Cents received for an order and not given back."""
        paid = [s for s in self.sessions.values() if s.is_paid and s.reference == reference]
        refs = {session.payment_ref for session in paid}
        given_back = sum(self._total_given_back(ref) for ref in refs)
        return sum(session.amount for session in paid) - given_back


@pytest.fixture
def bank(monkeypatch):
    bank = Bank()
    monkeypatch.setattr(settings, "stripe_secret_key", SecretStr("not-a-key"))
    monkeypatch.setattr(settings, "stripe_webhook_secret", SecretStr("whsec_test"))
    monkeypatch.setattr("app.payments.StripeProvider", lambda key: bank)
    return bank


@pytest.fixture
def start_paying(send):
    """Opens the payment page of an order and returns its session."""

    def _start(headers, order_id: int) -> str:
        response = send(f"/orders/{order_id}/pay", headers)
        assert response.status_code == 200, response.text
        return response.json()["url"].rsplit("/", 1)[1]

    return _start


@pytest.fixture
def webhook(send):
    """webhook("checkout.session.completed", session_id) is the bank telling us about something."""

    def _webhook(kind: str, subject: str, event_id: str | None = None):
        body = json.dumps(
            {
                "id": event_id or f"evt-{uuid.uuid4()}",
                "object": "event",
                "type": kind,
                "data": {"object": {"id": subject}},
            }
        )
        now = int(time.time())
        signature = hmac.new(b"whsec_test", f"{now}.{body}".encode(), hashlib.sha256).hexdigest()
        headers = {"Stripe-Signature": f"t={now},v1={signature}"}
        return send("/payments/webhook", headers, content=body)

    return _webhook


@pytest.fixture
def paid_order(buy, bank, start_paying, webhook):
    def _paid(headers, product_id: int) -> int:
        order_id = buy(headers, product_id)
        session_id = start_paying(headers, order_id)
        bank.pay(session_id)
        assert webhook("checkout.session.completed", session_id).status_code == 200
        return order_id

    return _paid


@pytest.fixture
def check_books(session_factory, bank):
    """check_books({product_id: how many there were}): every item and every cent is accounted for."""

    def _check(start: dict[int, int]) -> None:
        with session_factory() as db:
            sold: Counter[int] = Counter()
            for order in db.query(Order):
                paid = order.status not in (OrderStatus.PENDING, OrderStatus.CANCELLED)
                owed = to_cents(order.total_amount) if paid else 0
                assert bank.kept(order.checkout_key) == owed, f"{order.status} order {order.id}"
                if order.status != OrderStatus.CANCELLED:
                    sold.update({item.product_id: item.quantity for item in order.items})
            left = {product.id: product.stock for product in db.query(Product)}
        assert {i: left[i] + sold[i] for i in start} == start

    return _check
