"""Payments, cancellations and admins getting in each other's way.

check_books() is what must always hold: every item is either in the shop or in an order, and the
shop keeps money for the orders it will send and for no others.
"""

import pytest
from sqlalchemy import text

from app import ordering
from app.models import Refund

PAID, REFUND = "checkout.session.completed", "refund.updated"


@pytest.fixture
def order(client, send):
    def _order(headers, order_id: int) -> tuple[str, str]:
        body = send(f"/orders/{order_id}", headers, method="GET").json()
        return body["status"], body["payment_status"]

    return _order


def codes(*responses) -> list[int]:
    return [response.status_code for response in responses]


# ---- The Pay button ----


def test_a_double_click_on_pay_leaves_one_page_to_pay_on(
    send, buy, bank, meanwhile, customer, make_product
):
    pay = f"/orders/{buy(customer, make_product())}/pay"
    race = meanwhile(
        lambda: send(pay, customer), lambda: send(pay, customer), before="UPDATE orders"
    )
    assert codes(race.first, race.second) == [200, 200]
    assert len(bank.sessions) == 2  # both clicks did reach the bank
    assert race.first.json() == race.second.json()
    assert [f"https://bank.test/{s}" for s in bank.open_sessions()] == [race.first.json()["url"]]


def test_a_second_click_overtakes_the_first(send, buy, bank, customer, make_product):
    pay = f"/orders/{buy(customer, make_product())}/pay"
    second = []
    bank.after["open_session"] = lambda: second.append(send(pay, customer))
    first = send(pay, customer)
    assert first.json() == second[0].json()
    assert bank.open_sessions() == ["session-2"]


def test_many_clicks_on_pay(send, buy, bank, together, customer, make_product):
    pay = f"/orders/{buy(customer, make_product())}/pay"
    answers = together(*[lambda: send(pay, customer)] * 6)
    assert codes(*answers) == [200] * 6
    assert len({answer.json()["url"] for answer in answers}) == 1 == len(bank.open_sessions())


def test_cancelled_while_the_payment_page_is_being_made(
    send, buy, bank, customer, make_product, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)
    bank.after["open_session"] = lambda: send(f"/orders/{order_id}/cancel", customer)
    assert send(f"/orders/{order_id}/pay", customer).status_code == 409
    assert bank.open_sessions() == []
    check_books({dress: 1})


@pytest.mark.parametrize("action", ["cancel", "mark-paid"])
def test_a_page_that_was_just_made_is_closed_too(
    send, buy, bank, meanwhile, customer, admin, make_product, action
):
    order_id = buy(customer, make_product())
    race = meanwhile(
        lambda: send(f"/orders/{order_id}/pay", customer),
        lambda: send(f"/admin/orders/{order_id}/{action}", admin),
        before="UPDATE orders",
    )
    assert codes(race.first, race.second) == [200, 200]
    assert bank.open_sessions() == []  # or the customer can still pay


def test_time_runs_out_while_the_payment_page_is_being_made(
    send, buy, bank, expire, session_factory, customer, make_product, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)

    def sweep():
        expire(order_id)
        with session_factory() as db:
            ordering.release_expired(db)

    bank.after["open_session"] = sweep
    assert send(f"/orders/{order_id}/pay", customer).status_code == 409
    assert bank.open_sessions() == []
    check_books({dress: 1})


# ---- Paying and cancelling ----


@pytest.mark.parametrize("paying_first", [True, False])
def test_paying_and_cancelling_at_once(
    send,
    buy,
    bank,
    start_paying,
    webhook,
    meanwhile,
    customer,
    make_product,
    order,
    check_books,
    paying_first,
):
    dress = make_product(stock=3)
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    bank.pay(session_id)

    def pay():
        return webhook(PAID, session_id)

    def cancel():
        return send(f"/orders/{order_id}/cancel", customer)

    if paying_first:
        race = meanwhile(pay, cancel, before="UPDATE orders")
    else:
        race = meanwhile(cancel, pay, before="UPDATE products")
    assert codes(race.first, race.second) == [200, 200]
    assert order(customer, order_id) == ("CANCELLED", "REFUNDED")
    assert len(bank.asked) == 1
    check_books({dress: 3})


def test_paying_in_the_moment_before_the_page_closes(
    send, buy, bank, start_paying, customer, make_product, order, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    bank.before["close_session"] = lambda: bank.pay(session_id)
    assert send(f"/orders/{order_id}/cancel", customer).status_code == 200
    assert order(customer, order_id) == ("CANCELLED", "REFUNDED")
    check_books({dress: 1})


def test_two_messages_about_a_payment_after_the_order_was_cancelled(
    send, buy, bank, start_paying, webhook, meanwhile, customer, make_product, order, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    send(f"/orders/{order_id}/cancel", customer)
    bank.pay(session_id, though_closed=True)
    race = meanwhile(
        lambda: webhook(PAID, session_id),
        lambda: webhook(PAID, session_id),
        before="UPDATE orders",
    )
    assert codes(race.first, race.second) == [200, 200]
    assert order(customer, order_id) == ("CANCELLED", "REFUNDED")
    assert len(bank.asked) == 1
    check_books({dress: 1})


def test_everything_at_once(
    send,
    bank,
    buy,
    start_paying,
    webhook,
    expire,
    session_factory,
    together,
    customer,
    make_product,
    check_books,
):
    dress = make_product(stock=10)

    def sweep():
        with session_factory() as db:
            ordering.release_expired(db)
            ordering.send_refunds(db)

    for _ in range(8):
        order_id = buy(customer, dress)
        session_id = start_paying(customer, order_id)
        expire(order_id)

        def pay(session_id=session_id):
            bank.pay(session_id)
            return webhook(PAID, session_id)

        def press(button, order_id=order_id):
            return send(f"/orders/{order_id}/{button}", customer)

        answers = together(
            pay, sweep, lambda: press("cancel"), sweep, lambda: press("check-payment")
        )
        assert codes(*answers[::2]) == [200, 200, 200]
    sweep()
    check_books({dress: 10})


# ---- What the bank tells us ----


def test_the_same_message_twice_at_once(
    buy, bank, start_paying, webhook, meanwhile, customer, make_product, subjects, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    bank.pay(session_id)
    race = meanwhile(
        lambda: webhook(PAID, session_id, "evt-1"),
        lambda: webhook(PAID, session_id, "evt-1"),
        before="UPDATE orders",
    )
    assert (race.first.status_code, race.second.status_code) == (200, 200)
    assert subjects() == [f"Order #{order_id} confirmed"]
    check_books({dress: 1})


def test_a_repeated_message_takes_over_when_the_first_fails(
    buy, bank, start_paying, webhook, meanwhile, customer, make_product, order, monkeypatch
):
    order_id = buy(customer, make_product())
    session_id = start_paying(customer, order_id)
    bank.pay(session_id)

    settle = ordering.settle

    def fail_once(*_):
        monkeypatch.setattr(ordering, "settle", settle)
        raise RuntimeError("the server stopped here")

    monkeypatch.setattr(ordering, "settle", fail_once)
    race = meanwhile(
        lambda: webhook(PAID, session_id, "evt-1"),
        lambda: webhook(PAID, session_id, "evt-1"),
        after="INSERT INTO payment_events",
    )
    assert codes(race.first, race.second) == [500, 200]
    assert order(customer, order_id) == ("CONFIRMED", "PAID")


def test_the_message_and_the_return_page_at_once(
    send, buy, bank, start_paying, webhook, meanwhile, customer, make_product, subjects, check_books
):
    dress = make_product()
    order_id = buy(customer, dress)
    session_id = start_paying(customer, order_id)
    bank.pay(session_id)
    race = meanwhile(
        lambda: webhook(PAID, session_id),
        lambda: send(f"/orders/{order_id}/check-payment", customer),
        before="UPDATE orders",
    )
    assert codes(race.first, race.second) == [200, 200]
    assert race.second.json()["status"] == "CONFIRMED"
    assert subjects() == [f"Order #{order_id} confirmed"]
    check_books({dress: 1})


def test_late_news_does_not_undo_a_finished_refund(
    send, bank, paid_order, webhook, customer, make_product, order
):
    order_id = paid_order(customer, make_product())
    bank.refund_state = "processing"
    send(f"/orders/{order_id}/cancel", customer)
    assert order(customer, order_id) == ("CANCELLED", "REFUND_PENDING")
    [refund] = bank.refunds.values()

    def finish():
        bank.finish_refunds()
        assert webhook(REFUND, refund.id).status_code == 200

    # The first message has just asked how the refund is doing when a second one overtakes it.
    bank.after["get_refund"] = finish
    assert webhook("refund.created", refund.id).status_code == 200
    assert order(customer, order_id) == ("CANCELLED", "REFUNDED")


def test_two_messages_about_a_refund_made_at_the_bank(
    bank, paid_order, webhook, meanwhile, customer, make_product, order, db, check_books
):
    dress = make_product()
    order_id = paid_order(customer, dress)
    bank.refund("pi-session-1", "made-by-hand")
    race = meanwhile(
        lambda: webhook("refund.created", "re-made-by-hand"),
        lambda: webhook(REFUND, "re-made-by-hand"),
        after="SELECT refunds.id",  # it saw that this refund is not known here yet
    )
    assert order(customer, order_id) == ("CANCELLED", "REFUNDED")
    assert db.query(Refund).count() == 1
    check_books({dress: 1})
    assert codes(race.first, race.second) == [200, 200]


# ---- Two admins ----


def test_two_people_cancel_a_paid_order(
    send, bank, paid_order, meanwhile, customer, admin, make_product, subjects, check_books
):
    dress = make_product()
    order_id = paid_order(customer, dress)
    race = meanwhile(
        lambda: send(f"/admin/orders/{order_id}/cancel", admin),
        lambda: send(f"/orders/{order_id}/cancel", customer),
        before="UPDATE products",
    )
    assert codes(race.first, race.second) == [200, 200]
    assert len(bank.asked) == 1
    assert subjects() == [f"Order #{order_id} cancelled", f"Order #{order_id} confirmed"]
    check_books({dress: 1})


@pytest.mark.parametrize("shipping_first", [True, False])
def test_shipping_and_cancelling_at_once(
    send,
    paid_order,
    meanwhile,
    customer,
    admin,
    make_product,
    order,
    check_books,
    shipping_first,
):
    dress = make_product()
    order_id = paid_order(customer, dress)

    def ship():
        return send(f"/admin/orders/{order_id}/ship", admin, json={})

    def cancel():
        return send(f"/orders/{order_id}/cancel", customer)

    if shipping_first:
        race, outcome = meanwhile(ship, cancel, before="UPDATE orders"), ("SHIPPED", "PAID")
    else:
        race = meanwhile(cancel, ship, before="UPDATE products")
        outcome = ("CANCELLED", "REFUNDED")
    assert codes(race.first, race.second) == [200, 409]
    assert order(customer, order_id) == outcome
    check_books({dress: 1})


def test_two_admins_ship_the_same_order(
    send, paid_order, meanwhile, customer, admin, make_product, subjects
):
    url = f"/admin/orders/{paid_order(customer, make_product())}/ship"
    race = meanwhile(
        lambda: send(url, admin, json={"carrier": "UPS", "tracking_number": "111"}),
        lambda: send(url, admin, json={"carrier": "UPS", "tracking_number": "222"}),
        before="UPDATE orders",
    )
    assert codes(race.first, race.second) == [200, 200]
    assert race.second.json()["tracking_number"] == "222"
    assert sum("shipped" in subject for subject in subjects()) == 1


@pytest.mark.parametrize("action", ["mark-paid", "deliver", "retry-refund"])
def test_two_admins_press_the_same_button(
    send, bank, buy, paid_order, meanwhile, session_factory, customer, admin, make_product, action
):
    if action == "mark-paid":
        order_id = buy(customer, make_product())
    else:
        order_id = paid_order(customer, make_product())
    url = f"/admin/orders/{order_id}"
    if action == "deliver":
        send(f"{url}/ship", admin, json={})
    if action == "retry-refund":
        bank.refund_state = "failed"
        send(f"{url}/cancel", admin)
        bank.refund_state = "succeeded"
        bank.asked.clear()
    race = meanwhile(
        lambda: send(f"{url}/{action}", admin),
        lambda: send(f"{url}/{action}", admin),
        before="UPDATE",
    )
    assert codes(race.first, race.second) == [200, 409]
    if action == "retry-refund":
        assert bank.asked == ["refund-pi-session-1-2"]


# ---- The bank can be slow ----


def test_nothing_is_locked_while_the_bank_is_asked(
    send, engine, bank, buy, paid_order, start_paying, expire, session_factory, customer, admin,
    make_product,
):  # fmt: skip
    def nothing_locked():
        with engine.connect() as connection:
            for table in ("users", "products", "orders", "refunds"):
                connection.execute(text(f"SELECT 1 FROM {table} FOR UPDATE NOWAIT"))

    bank.on_every_call = nothing_locked
    dress = make_product(stock=9)

    refunded = paid_order(customer, dress)
    bank.refund_state = "failed"
    assert send(f"/orders/{refunded}/cancel", customer).status_code == 200
    assert send(f"/admin/orders/{refunded}/retry-refund", admin).status_code == 200

    by_hand = buy(customer, dress)
    start_paying(customer, by_hand)
    assert send(f"/orders/{by_hand}/check-payment", customer).status_code == 200
    assert send(f"/admin/orders/{by_hand}/mark-paid", admin).status_code == 200

    clicked_twice = buy(customer, dress)
    pay = f"/orders/{clicked_twice}/pay"
    bank.after["open_session"] = lambda: send(pay, customer)
    assert send(pay, customer).status_code == 200

    expire(clicked_twice)
    with session_factory() as db:
        assert ordering.release_expired(db) == 1
    assert bank.open_sessions() == []


def test_no_database_connection_waits_for_the_bank(
    send, engine, bank, buy, start_paying, webhook, expire, session_factory, customer, admin,
    make_product, db,
):  # fmt: skip
    """Or a bank that doesn't answer takes the whole shop down with it."""
    in_use = []
    bank.on_every_call = lambda: in_use.append(engine.pool.checkedout())
    dress = make_product(stock=9)
    db.rollback()  # the fixtures' own connection

    def new_order() -> str:
        return f"/orders/{buy(customer, dress)}"

    def check(calls: int, response=None) -> None:
        """The bank was asked this often since the last check, and nothing was in use then."""
        assert response is None or response.status_code == 200, response.text
        assert in_use == [0] * calls
        in_use.clear()

    paid = new_order()
    check(1, send(f"{paid}/pay", customer))
    check(1, send(f"{paid}/pay", customer))  # finds the same page again
    check(1, send(f"{paid}/check-payment", customer))
    bank.pay("session-1")
    check(1, webhook(PAID, "session-1"))
    bank.refund_state = "failed"
    check(1, send(f"{paid}/cancel", customer))
    bank.refund_state = "succeeded"
    check(1, send(f"/admin{paid}/retry-refund", admin))
    check(2, webhook(REFUND, "re-refund-pi-session-1-2"))

    by_hand = new_order()
    check(1, send(f"{by_hand}/pay", customer))
    check(2, send(f"/admin{by_hand}/mark-paid", admin))

    cancelled = new_order()
    check(1, send(f"{cancelled}/pay", customer))
    with bank.lock:
        bank.sessions["session-unknown"] = bank.sessions.pop("session-3")
    check(2, send(f"{cancelled}/pay", customer))  # the bank doesn't know the page, so a new one
    check(1, send(f"{cancelled}/cancel", customer))

    clicked_twice = new_order()
    bank.after["open_session"] = lambda: send(f"{clicked_twice}/pay", customer)
    check(4, send(f"{clicked_twice}/pay", customer))
    expire(int(clicked_twice.rsplit("/", 1)[1]))
    with session_factory() as sweeper:
        assert ordering.release_expired(sweeper) == 1
    check(1)
