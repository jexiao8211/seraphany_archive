"""Several copies of the clean-up loop at the same time."""

from collections import Counter
from datetime import timedelta

import pytest

from app import emails, maintenance, ordering
from app.config import settings
from app.models import Email, LoginSession, Order, RateLimit, User, utcnow


@pytest.fixture
def sweep(session_factory):
    """sweep(job) runs one job of the loop, as app.maintenance does, but doesn't hide errors."""

    def _sweep(job):
        with session_factory() as db:
            return job(db)

    return _sweep


@pytest.fixture
def mailbox(monkeypatch) -> list[str]:
    """Turns on sending, into a list of recipients."""
    sent: list[str] = []
    monkeypatch.setattr(settings, "smtp_host", "mail.test")
    monkeypatch.setattr(emails, "_send", lambda mail: sent.append(mail.recipient))
    return sent


# ---- Orders that ran out ----


def test_an_order_that_ran_out_is_put_back_once(
    sweep, buy, expire, meanwhile, customer, make_product, stock, subjects
):
    dress = make_product(stock=2)
    order_id = buy(customer, dress)
    expire(order_id)
    meanwhile(
        lambda: sweep(ordering.release_expired),
        lambda: sweep(ordering.release_expired),
        before="UPDATE products",
    )
    assert stock(dress) == 2
    assert subjects() == [f"Order #{order_id} cancelled"]


def test_two_sweeps_and_a_cancellation(
    sweep, send, buy, expire, together, customer, make_product, stock
):
    dress = make_product(stock=3)
    for _ in range(5):
        order_ids = [buy(customer, dress) for _ in range(3)]
        for order_id in order_ids:
            expire(order_id)
        together(
            lambda: sweep(ordering.release_expired),
            lambda: sweep(ordering.release_expired),
            *(lambda i=i: send(f"/orders/{i}/cancel", customer) for i in order_ids),
        )
        assert stock(dress) == 3


def test_a_payment_while_two_sweeps_give_up_on_the_order(
    sweep, buy, bank, start_paying, webhook, expire, meanwhile, customer, make_product, db,
    check_books,
):  # fmt: skip
    dress = make_product()
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    expire(order_id)

    def pay():
        bank.pay(session_id)
        # A whole other sweep, just before this one closes the payment page.
        sweep(ordering.release_expired)

    bank.before["close_session"] = pay
    meanwhile(
        lambda: sweep(ordering.release_expired),
        lambda: webhook("checkout.session.completed", session_id),
        before="UPDATE orders",
    )
    assert db.get(Order, order_id).status == "CONFIRMED"
    check_books({dress: 1})


# ---- Refunds ----


@pytest.fixture
def two_refunds(send, bank, paid_order, login, customer, make_product, db):
    """Two cancelled orders whose refunds are still in the queue."""
    order_ids = [paid_order(customer, make_product()) for _ in range(2)]
    for order_id in order_ids:
        ordering._cancel(db, ordering.lock_order(db, order_id))
        db.commit()
    return order_ids


def test_a_refund_being_picked_up_is_left_alone(sweep, bank, two_refunds, meanwhile, check_books):
    race = meanwhile(
        lambda: sweep(ordering.send_refunds),
        lambda: sweep(ordering.send_refunds),
        before="UPDATE refunds",
    )
    assert (race.first, race.second) == (1, 1)  # one each
    assert not race.second_waited
    assert sorted(bank.asked) == ["refund-pi-session-1-1", "refund-pi-session-2-1"]
    check_books({1: 1, 2: 1})


def test_a_refund_the_bank_is_working_on_is_left_alone(sweep, bank, two_refunds):
    others = []
    bank.before["refund"] = lambda: others.append(sweep(ordering.send_refunds))
    assert sweep(ordering.send_refunds) == 1
    assert others == [1]
    assert max(Counter(bank.asked).values()) == 1


# ---- Mail ----


@pytest.fixture
def two_mails(db, mailbox):
    for recipient in ("a@example.com", "b@example.com"):
        emails.queue(db, recipient, "Hello", "Text")
    db.commit()


def test_a_mail_being_picked_up_is_left_alone(two_mails, mailbox, session_factory, meanwhile):
    race = meanwhile(
        lambda: emails.send_queued(session_factory),
        lambda: emails.send_queued(session_factory),
        before="UPDATE emails",
    )
    assert (race.first, race.second) == (1, 1)
    assert not race.second_waited
    assert sorted(mailbox) == ["a@example.com", "b@example.com"]


def test_a_mail_being_sent_is_left_alone(two_mails, monkeypatch, session_factory):
    sent = []

    def slow_send(mail):
        if not sent:
            sent.append(mail.recipient)
            assert emails.send_queued(session_factory) == 1  # only the other one
        else:
            sent.append(mail.recipient)

    monkeypatch.setattr(emails, "_send", slow_send)
    assert emails.send_queued(session_factory) == 1
    assert sent == ["a@example.com", "b@example.com"]


def test_many_mails_and_many_sweepers(db, mailbox, session_factory, together):
    for n in range(30):
        emails.queue(db, f"{n}@example.com", "Hello", "Text")
    db.commit()
    handled = together(*[lambda: emails.send_queued(session_factory)] * 5)
    assert sum(handled) == 30
    assert sorted(mailbox) == sorted(f"{n}@example.com" for n in range(30))
    assert {mail.status for mail in db.query(Email)} == {"SENT"}


# ---- The whole loop ----


def test_several_copies_of_the_whole_loop(
    login, buy, expire, make_product, stock, mailbox, session_factory, together, db, caplog
):
    dress = make_product(stock=20)
    for n in range(5):
        expire(buy(login(f"{n}@example.com"), dress))
    old, user_id = utcnow() - timedelta(days=1), db.query(User.id).first()[0]
    db.add_all(LoginSession(token_hash=f"{n}", user_id=user_id, expires_at=old) for n in range(50))
    db.add_all(RateLimit(key=f"{n}", count=1, expires_at=old) for n in range(50))
    db.commit()

    together(*[lambda: maintenance.run_once(session_factory)] * 4)
    maintenance.run_once(session_factory)

    assert "A maintenance job failed" not in caplog.text
    assert stock(dress) == 20
    assert sorted(mailbox) == [f"{n}@example.com" for n in range(5)]
    assert db.query(LoginSession).count() == 5
    assert db.query(RateLimit).filter(RateLimit.expires_at < utcnow()).count() == 0
