"""Paying with Stripe. The real Stripe library runs; only the network under it is pretend."""

import json
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from functools import partial
from urllib.parse import parse_qsl, urlparse

import pytest
import requests
import stripe
from pydantic import SecretStr
from sqlalchemy import event

from app import maintenance
from app.config import settings
from app.models import GRACE, Order, PaymentEvent, Product, Refund, ShippingRate, TaxRate, utcnow
from app.payments import STRIPE_REQUESTS_AT_ONCE, PaymentError, StripeProvider, to_cents

SECRET = "whsec_test"


class FakeStripe(stripe.HTTPClient):
    """Stripe's side of the network, as its API reference describes it."""

    name = "fake"

    def __init__(self) -> None:
        super().__init__()
        self.sessions: dict[str, dict] = {}
        self.refunds: dict[str, dict] = {}
        self.paid: dict[str, int] = {}  # cents per payment
        self.answers: dict[str, tuple] = {}  # per idempotency key
        self.down: str | None = None  # requests with this in their address fail
        self.lost: str | None = None  # these are carried out, but the answer never arrives
        self.refund_status = "succeeded"
        self.keeps_open = False  # refuses to expire a page, for instance in mid-payment
        self.during_create: Callable[[], object] | None = None  # runs once

    # ---- What customers and the Stripe dashboard do ----

    def pay(self, session: dict, amount: int | None = None) -> str:
        assert session["status"] == "open"
        payment = f"pi_{len(self.paid) + 1}"
        if amount is not None:
            session["amount_total"] = amount
        self.paid[payment] = session["amount_total"]
        session.update(status="complete", payment_status="paid", payment_intent=payment, url=None)
        return payment

    def expire(self, session: dict) -> None:
        session.update(status="expired", url=None)

    def refund(self, payment: str, amount: int) -> dict:
        # failure_reason is only there once a refund has failed.
        refund = {
            "id": f"re_{len(self.refunds) + 1}",
            "object": "refund",
            "amount": amount,
            "currency": "usd",
            "payment_intent": payment,
            "status": self.refund_status,
        }
        self.refunds[refund["id"]] = refund
        return refund

    def fail_refund(self, refund: dict) -> None:
        refund.update(status="failed", failure_reason="expired_or_canceled_card")

    def given_back(self, payment: str) -> int:
        return sum(
            refund["amount"]
            for refund in self.refunds.values()
            if refund["payment_intent"] == payment and refund["status"] != "failed"
        )

    # ---- The API ----

    def _sleep_time_seconds(self, num_retries: int) -> float:
        return 0

    def request(self, method, url, headers, post_data=None, **_):
        address = urlparse(url)
        path = address.path.removeprefix("/v1/")
        if self.down is not None and self.down in path:
            raise stripe.APIConnectionError("Stripe can't be reached", should_retry=True)
        params = dict(parse_qsl(post_data or address.query))
        key = headers.get("Idempotency-Key") if method == "post" else None
        if key in self.answers:
            asked, answer = self.answers[key]
            assert asked == (path, params), "one idempotency key for two different requests"
        else:
            status, body = self._answer(method, path, params)
            answer = json.dumps(body), status, {}
            if key:
                self.answers[key] = (path, params), answer
        if self.lost is not None and self.lost in path:
            raise stripe.APIConnectionError("The connection was cut", should_retry=False)
        return answer

    def _answer(self, method: str, path: str, params: dict) -> tuple[int, dict]:
        def error(message: str, status: int = 400, **more) -> tuple[int, dict]:
            body = {"type": "invalid_request_error", "message": message}
            return status, {"error": body | more}

        kind, _, rest = path.removeprefix("checkout/").partition("/")
        if method == "post" and path == "checkout/sessions":
            return 200, self._create_session(params)
        if method == "post" and path == "refunds":
            payment = params["payment_intent"]
            left = self.paid[payment] - self.given_back(payment)
            amount = int(params.get("amount", left))
            if left == 0:
                return error("Already refunded", code="charge_already_refunded")
            if amount > left:
                return error("Refund amount is greater than unrefunded amount on charge")
            return 200, self.refund(payment, amount)

        if method == "get" and path == "checkout/sessions":  # a search
            payment = params["payment_intent"]
            found = [s for s in self.sessions.values() if s["payment_intent"] == payment]
            return 200, {"object": "list", "data": found, "has_more": False}
        if method == "get" and path == "refunds":
            payment = params["payment_intent"]
            found = [r for r in self.refunds.values() if r["payment_intent"] == payment]
            return 200, {"object": "list", "data": found, "has_more": False}

        record_id, _, action = rest.partition("/")
        record = (self.sessions if kind == "sessions" else self.refunds).get(record_id)
        if record is None:
            return error(f"No such record: {record_id}", 404, code="resource_missing")
        if action == "expire":
            if record["status"] != "open" or self.keeps_open:
                return error("Only Checkout Sessions with a status in ['open'] can be expired")
            self.expire(record)
        return 200, record

    def _create_session(self, params: dict) -> dict:
        if hook := self.during_create:
            self.during_create = None
            hook()
        lines = []
        while (line := f"line_items[{len(lines)}]") + "[quantity]" in params:
            price = f"{line}[price_data]"
            assert params[f"{price}[currency]"] == "usd"
            lines.append(
                (
                    params[f"{price}[product_data][name]"],
                    int(params[f"{price}[unit_amount]"]),
                    int(params[f"{line}[quantity]"]),
                )
            )
        session_id = f"cs_test_{len(self.sessions) + 1}"
        self.sessions[session_id] = {
            "id": session_id,
            "object": "checkout.session",
            "client_reference_id": params["client_reference_id"],
            "amount_total": sum(price * quantity for _, price, quantity in lines),
            "currency": "usd",
            "expires_at": int(params["expires_at"]),
            "payment_intent": None,
            "payment_status": "unpaid",
            "status": "open",
            "url": f"https://checkout.stripe.com/c/pay/{session_id}",
        }
        self.asked, self.lines = params, lines
        return self.sessions[session_id]


@pytest.fixture
def fake(monkeypatch):
    fake = FakeStripe()
    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(settings, "stripe_secret_key", SecretStr("sk_test_fake"))
    monkeypatch.setattr(settings, "stripe_webhook_secret", SecretStr(SECRET))
    monkeypatch.setattr(settings, "shop_email", "shop@example.com")
    monkeypatch.setattr(stripe, "RequestsClient", lambda **_: fake)
    return fake


@pytest.fixture
def tell(client):
    """tell("refund.updated", refund) delivers a signed message, as Stripe's servers do."""

    def _tell(kind: str, about: dict, *, event_id=None, secret=SECRET, age=0, header=None):
        body = json.dumps(
            {
                "id": event_id or f"evt_{uuid.uuid4().hex}",
                "object": "event",
                "type": kind,
                "data": {"object": about},
            }
        )
        if header is None:
            header = stripe.WebhookSignature.generate_signature_header(
                body, secret, int(time.time()) - age
            )
        return client.post(
            "/payments/webhook", content=body.encode(), headers={"Stripe-Signature": header}
        )

    return _tell


@dataclass
class Purchase:
    """One order for the only one of a product, with its payment page open."""

    id: int
    session: dict
    product_id: int


@pytest.fixture
def buy(client, fake, checkout, customer, make_product):
    def _buy(**product) -> Purchase:
        product_id = make_product(**product)
        order_id = checkout(customer, (product_id, 1)).json()["id"]
        url = client.post(f"/orders/{order_id}/pay", headers=customer).json()["url"]
        return Purchase(order_id, fake.sessions[url.rsplit("/", 1)[1]], product_id)

    return _buy


@pytest.fixture
def bought(buy, fake, tell):
    """An order that is paid for, and known to be."""
    purchase = buy()
    fake.pay(purchase.session)
    assert tell("checkout.session.completed", purchase.session).status_code == 200
    return purchase


@pytest.fixture
def look(client, admin):
    """look(id) gives the order's status and payment status."""

    def _look(order_id: int) -> tuple[str, str]:
        order = client.get(f"/admin/orders/{order_id}", headers=admin).json()
        return order["status"], order["payment_status"]

    return _look


@pytest.fixture
def do(client, customer):
    """do(order_id, "cancel") presses that button as the customer."""

    def _do(order_id: int, action: str):
        return client.post(f"/orders/{order_id}/{action}", headers=customer)

    return _do


@pytest.fixture
def later(db, session_factory):
    """Some time passes, then the clean-up loop runs."""

    def _later() -> None:
        past = utcnow() - timedelta(seconds=1)
        db.query(Order).update({"expires_at": past})
        db.query(Refund).update({"next_attempt_at": past})
        db.commit()
        maintenance.run_once(session_factory)

    return _later


PENDING, CONFIRMED = ("PENDING", "UNPAID"), ("CONFIRMED", "PAID")
CANCELLED, REFUNDED = ("CANCELLED", "UNPAID"), ("CANCELLED", "REFUNDED")
REFUND_PENDING = ("CANCELLED", "REFUND_PENDING")
REFUND_FAILED = ("CANCELLED", "REFUND_FAILED")


# ---- Amounts ----


@pytest.mark.parametrize(
    "amount, cents",
    [("0.01", 1), ("19.99", 1999), ("0.29", 29), ("1.10", 110), ("99999999.99", 9999999999)],
)
def test_money_becomes_whole_cents(amount, cents):
    assert to_cents(Decimal(amount)) == cents


def test_payment_page_shows_every_part_of_the_total(client, db, fake, checkout, customer, do):
    db.query(ShippingRate).update({"price": Decimal("8.25"), "name": "Post"})
    db.add(TaxRate(country="US", state="NY", percent="8.875"))
    dress = Product(name="Dress", description="", price=Decimal("19.99"), category="x", stock=3)
    bag = Product(name="Bag", description="", price=Decimal("0.29"), category="x", stock=1)
    db.add_all([dress, bag])
    db.commit()
    order = checkout(customer, (dress.id, 3), (bag.id, 1)).json()
    do(order["id"], "pay")
    assert fake.lines == [
        ("Dress", 1999, 3),
        ("Bag", 29, 1),
        ("Shipping: Post", 825, 1),
        ("Tax", 535, 1),
    ]
    (session,) = fake.sessions.values()
    assert session["amount_total"] == round(order["total_amount"] * 100) == 7386
    assert fake.asked["customer_email"] == "customer@example.com"
    for page in ("success_url", "cancel_url"):
        assert fake.asked[page].startswith(f"{settings.site_url}/orders/{order['id']}")


def test_free_shipping_and_no_tax_add_no_lines(buy, fake):
    buy(name="Hat")
    assert [name for name, *_ in fake.lines] == ["Hat"]


# ---- Paying ----


def test_order_is_confirmed_when_stripe_says_it_is_paid(buy, fake, tell, look, stock, mails, do):
    purchase = buy()
    assert purchase.session["url"].startswith("https://checkout.stripe.com/")
    assert look(purchase.id) == PENDING
    fake.pay(purchase.session)
    assert tell("checkout.session.completed", purchase.session).status_code == 200
    assert look(purchase.id) == CONFIRMED
    assert stock(purchase.product_id) == 0
    assert [recipient for recipient, _ in mails()] == ["customer@example.com", "shop@example.com"]
    assert do(purchase.id, "pay").status_code == 409


def test_items_stay_held_for_longer_than_the_payment_page(buy, db):
    purchase = buy()
    left = db.get(Order, purchase.id).expires_at.timestamp() - purchase.session["expires_at"]
    assert left == 5 * 60
    assert purchase.session["expires_at"] - time.time() > 30 * 60  # the least Stripe accepts


def test_paying_stops_a_little_before_the_items_are_released(client, customer, buy, db, do):
    purchase = buy()

    def shown() -> dict:
        return client.get(f"/orders/{purchase.id}", headers=customer).json()

    until = datetime.fromisoformat(shown()["pay_until"])
    assert until.timestamp() == purchase.session["expires_at"] and shown()["can_pay"]
    db.get(Order, purchase.id).expires_at = utcnow() + GRACE / 2
    db.commit()
    assert not shown()["can_pay"] and shown()["status"] == "PENDING"
    assert do(purchase.id, "pay").status_code == 409


def test_pay_button_opens_the_same_page_again(buy, fake, do):
    purchase = buy()
    assert do(purchase.id, "pay").json()["url"] == purchase.session["url"]
    assert len(fake.sessions) == 1


def test_a_message_is_not_believed_without_asking_stripe(buy, tell, look):
    """It may be old. What it says about the payment is not used."""
    purchase = buy()
    claim = purchase.session | {"status": "complete", "payment_status": "paid"}
    assert tell("checkout.session.completed", claim).status_code == 200
    assert look(purchase.id) == PENDING


def test_lost_message_is_made_up_for_by_the_return_page(buy, fake, do, look, tell, mails):
    purchase = buy()
    assert do(purchase.id, "check-payment").json()["status"] == "PENDING"
    fake.pay(purchase.session)
    assert do(purchase.id, "check-payment").json()["status"] == "CONFIRMED"
    before = mails()
    tell("checkout.session.completed", purchase.session)  # late after all
    assert look(purchase.id) == CONFIRMED and mails() == before


def test_pay_button_notices_that_it_is_already_paid(buy, fake, do, look):
    purchase = buy()
    fake.pay(purchase.session)
    assert do(purchase.id, "pay").status_code == 409
    assert look(purchase.id) == CONFIRMED


def test_clean_up_finds_a_payment_nobody_heard_of(buy, fake, later, look, stock):
    purchase = buy()
    fake.pay(purchase.session)
    later()
    assert look(purchase.id) == CONFIRMED and stock(purchase.product_id) == 0


# ---- Messages from Stripe ----


@pytest.mark.parametrize(
    "forgery",
    [{"secret": "whsec_wrong"}, {"age": 600}, {"header": ""}, {"header": "t=1,v1=abc"}],
)
def test_forged_messages_are_refused(buy, fake, tell, look, db, forgery):
    purchase = buy()
    fake.pay(purchase.session)
    response = tell("checkout.session.completed", purchase.session, **forgery)
    assert response.status_code == 400
    assert look(purchase.id) == PENDING and db.query(PaymentEvent).count() == 0


def test_webhook_does_not_exist_without_stripe(client, tell):
    assert tell("checkout.session.completed", {"id": "cs_test_1"}).status_code == 404


def test_the_same_message_twice_counts_once(buy, fake, tell, look, mails, stock):
    purchase = buy()
    fake.pay(purchase.session)
    for _ in "ab":
        response = tell("checkout.session.completed", purchase.session, event_id="evt_1")
        assert response.status_code == 200
    assert look(purchase.id) == CONFIRMED and len(mails()) == 2


def test_late_and_repeated_messages_change_nothing(bought, tell, look, mails, stock):
    before = mails()
    for kind in ("checkout.session.completed", "checkout.session.expired"):
        assert tell(kind, bought.session).status_code == 200
    assert look(bought.id) == CONFIRMED
    assert mails() == before and stock(bought.product_id) == 0


@pytest.mark.parametrize(
    "kind, about",
    [
        ("customer.created", {"id": "cus_1", "object": "customer"}),
        ("balance.available", {"object": "balance", "available": []}),  # has no id
    ],
)
def test_other_kinds_of_message_are_ignored(fake, tell, kind, about):
    assert tell(kind, about).status_code == 200


@pytest.mark.parametrize("reference", ["7a4d4e1c-0000-4000-8000-000000000000", None])
def test_payments_for_something_else_are_ignored(buy, fake, tell, look, reference):
    """The same Stripe account may be used outside this shop."""
    purchase = buy()
    session = purchase.session | {"id": "cs_other", "client_reference_id": reference}
    fake.sessions["cs_other"] = session
    fake.pay(session)
    assert tell("checkout.session.completed", session).status_code == 200
    assert look(purchase.id) == PENDING and not fake.refunds


# ---- Wrong, late and double payments ----


@pytest.mark.parametrize("wrong", [{"amount": 9999}, {"amount": 10001}, {"currency": "eur"}])
def test_wrong_payment_is_given_back(client, admin, buy, fake, tell, look, stock, wrong):
    purchase = buy(price=100)
    payment = fake.pay(purchase.session, wrong.get("amount"))
    purchase.session["currency"] = wrong.get("currency", "usd")
    for _ in "ab":
        assert tell("checkout.session.completed", purchase.session).status_code == 200
    assert look(purchase.id) == REFUNDED
    assert fake.given_back(payment) == fake.paid[payment]  # what was paid, not the price
    (shown,) = client.get(f"/admin/orders/{purchase.id}", headers=admin).json()["refunds"]
    assert round(shown["amount"] * 100) == fake.paid[payment]
    assert stock(purchase.product_id) == 1


@pytest.fixture
def place(checkout, customer, make_product):
    """An order whose payment page was never opened."""

    def _place() -> tuple[int, int]:
        product_id = make_product()
        return checkout(customer, (product_id, 1)).json()["id"], product_id

    return _place


def test_cancelling_while_the_payment_page_opens(fake, place, do, look, stock):
    order_id, product_id = place()
    fake.during_create = lambda: do(order_id, "cancel")
    assert do(order_id, "pay").status_code == 409
    assert look(order_id) == CANCELLED and stock(product_id) == 1
    (session,) = fake.sessions.values()
    assert session["status"] == "expired"  # nobody can pay for it any more


def test_payment_that_arrives_after_cancelling_is_given_back(
    fake, place, do, tell, look, stock, mails
):
    order_id, product_id = place()

    def cancel():
        do(order_id, "cancel")
        fake.down = "expire"  # so the payment page stays open

    fake.during_create = cancel
    assert do(order_id, "pay").status_code == 502
    fake.down = None
    (session,) = fake.sessions.values()
    payment = fake.pay(session)
    for _ in "ab":
        assert tell("checkout.session.completed", session).status_code == 200
    assert look(order_id) == REFUNDED and stock(product_id) == 1
    assert fake.given_back(payment) == 10000 and len(fake.refunds) == 1
    # Once for the cancellation, and once more to say that the money is coming back.
    assert mails() == [("customer@example.com", f"Order #{order_id} cancelled")] * 2


def test_two_clicks_on_pay_leave_one_page(fake, place, do):
    order_id, _ = place()
    urls = []
    fake.during_create = lambda: urls.append(do(order_id, "pay").json()["url"])
    urls.append(do(order_id, "pay").json()["url"])
    assert urls[0] == urls[1]
    assert sorted(session["status"] for session in fake.sessions.values()) == ["expired", "open"]


def test_second_payment_for_an_order_is_given_back(fake, place, do, tell, look, stock, mails):
    order_id, product_id = place()

    def click_again():
        do(order_id, "pay")
        fake.down = "expire"

    fake.during_create = click_again
    assert do(order_id, "pay").status_code == 502
    fake.down = None
    kept, extra = fake.sessions.values()
    first, second = fake.pay(kept), fake.pay(extra)
    for session in (kept, extra, kept, extra):
        assert tell("checkout.session.completed", session).status_code == 200
    assert look(order_id) == CONFIRMED and stock(product_id) == 0
    assert (fake.given_back(first), fake.given_back(second)) == (0, 10000)
    assert len(mails()) == 2  # the usual two, nothing about a cancellation

    assert do(order_id, "cancel").status_code == 200  # the first one can still be given back
    assert look(order_id) == REFUNDED and stock(product_id) == 1
    assert (fake.given_back(first), fake.given_back(second)) == (10000, 10000)


# ---- Cancelling and running out ----


def test_payment_page_that_ran_out_cancels_the_order_once(buy, fake, tell, look, stock, mails):
    purchase = buy()
    fake.expire(purchase.session)
    for _ in "ab":
        assert tell("checkout.session.expired", purchase.session).status_code == 200
    assert look(purchase.id) == CANCELLED and stock(purchase.product_id) == 1
    assert len(mails()) == 1


def test_an_expired_page_that_was_never_used_does_not_cancel(fake, place, do, tell, look, stock):
    """A second click left an unused page behind. Its end means nothing."""
    order_id, product_id = place()
    fake.during_create = lambda: do(order_id, "pay")
    do(order_id, "pay")
    unused = next(s for s in fake.sessions.values() if s["status"] == "expired")
    assert tell("checkout.session.expired", unused).status_code == 200
    assert look(order_id) == PENDING and stock(product_id) == 0


def test_cancelling_closes_the_payment_page(buy, do, look, stock, tell, later):
    purchase = buy()
    assert do(purchase.id, "cancel").json()["status"] == "CANCELLED"
    assert purchase.session["status"] == "expired"
    tell("checkout.session.expired", purchase.session)
    later()
    assert look(purchase.id) == CANCELLED and stock(purchase.product_id) == 1


def test_cancelling_just_after_paying_gives_the_money_back(buy, fake, do, look, stock, tell):
    purchase = buy()
    payment = fake.pay(purchase.session)
    assert do(purchase.id, "cancel").status_code == 200
    tell("checkout.session.completed", purchase.session)
    assert look(purchase.id) == REFUNDED and stock(purchase.product_id) == 1
    assert fake.given_back(payment) == 10000 and len(fake.refunds) == 1


def test_admin_marks_as_paid_what_was_just_paid_online(client, admin, buy, fake, look, do):
    purchase = buy()
    payment = fake.pay(purchase.session)
    url = f"/admin/orders/{purchase.id}/mark-paid"
    assert client.post(url, headers=admin).json()["payment_ref"] == payment
    do(purchase.id, "cancel")
    assert look(purchase.id) == REFUNDED


def test_marking_as_paid_closes_the_payment_page(client, admin, buy, tell, look, stock):
    purchase = buy()
    assert client.post(f"/admin/orders/{purchase.id}/mark-paid", headers=admin).status_code == 200
    assert purchase.session["status"] == "expired"
    tell("checkout.session.expired", purchase.session)
    assert look(purchase.id) == CONFIRMED and stock(purchase.product_id) == 0


def test_marking_as_paid_survives_a_lost_answer(client, admin, buy, fake, tell, look, stock):
    """Closing the page makes Stripe say that it ran out, which cancels an unpaid order."""
    purchase = buy()
    fake.lost = "expire"
    assert client.post(f"/admin/orders/{purchase.id}/mark-paid", headers=admin).status_code == 200
    assert purchase.session["status"] == "expired"
    fake.lost = None
    assert tell("checkout.session.expired", purchase.session).status_code == 200
    assert look(purchase.id) == CONFIRMED and stock(purchase.product_id) == 0


def test_paying_online_after_an_admin_marked_it_as_paid(
    client, admin, buy, fake, tell, look, stock
):
    purchase = buy()
    fake.down = "expire"  # so the payment page stays open
    assert client.post(f"/admin/orders/{purchase.id}/mark-paid", headers=admin).status_code == 200
    fake.down = None
    payment = fake.pay(purchase.session)
    assert tell("checkout.session.completed", purchase.session).status_code == 200
    assert look(purchase.id) == CONFIRMED and stock(purchase.product_id) == 0
    assert fake.given_back(payment) == 10000


# ---- Payment pages that Stripe doesn't know, made with other keys ----


@pytest.mark.parametrize("who", ["customer", "admin", "clean-up"])
def test_order_with_an_unknown_payment_page_can_be_closed(
    request, client, buy, fake, later, look, stock, who
):
    purchase = buy()
    fake.sessions.clear()
    if who == "clean-up":
        later()
    else:
        url = f"/orders/{purchase.id}/cancel"
        headers = request.getfixturevalue(who)
        response = client.post(f"/admin{url}" if who == "admin" else url, headers=headers)
        assert response.status_code == 200
    assert look(purchase.id) == CANCELLED and stock(purchase.product_id) == 1


def test_other_buttons_with_an_unknown_payment_page(client, admin, buy, fake, do, look):
    purchase = buy()
    fake.sessions["cs_other"] = fake.sessions.pop(purchase.session["id"])
    assert do(purchase.id, "check-payment").json()["status"] == "PENDING"
    url = do(purchase.id, "pay").json()["url"]  # a new page
    assert do(purchase.id, "pay").json()["url"] == url
    fake.sessions.clear()
    assert client.post(f"/admin/orders/{purchase.id}/mark-paid", headers=admin).status_code == 200
    assert look(purchase.id) == CONFIRMED


def test_message_about_an_unknown_payment_page_is_not_used_up(buy, fake, tell, look):
    """With the wrong key for a while, a real payment must still be heard of afterwards."""
    purchase = buy()
    fake.pay(purchase.session)
    fake.sessions.clear()
    message = "checkout.session.completed", purchase.session
    assert tell(*message, event_id="evt_1").status_code == 502
    fake.sessions[purchase.session["id"]] = purchase.session
    assert tell(*message, event_id="evt_1").status_code == 200
    assert look(purchase.id) == CONFIRMED


# ---- Stripe can't be reached ----


def test_stripe_is_not_waited_for_long(monkeypatch):
    """This uses the network code that the other tests replace."""
    waits = []

    def hang(*_, timeout, **__):
        waits.append(timeout)
        raise requests.Timeout

    monkeypatch.setattr(requests.Session, "request", hang)
    with pytest.raises(PaymentError):
        StripeProvider("sk_test_fake").get_session("cs_test_1")
    assert waits == [10, 10]


def test_only_a_few_visitors_wait_for_a_silent_stripe(monkeypatch):
    """Or they would keep everyone else out of the shop."""
    waiting, answer = threading.Semaphore(0), threading.Event()

    def hang(*_, **__):
        waiting.release()
        answer.wait(20)
        raise requests.Timeout

    monkeypatch.setattr(requests.Session, "request", hang)
    ask = partial(StripeProvider("sk_test_fake").get_session, "cs_test_1")
    with ThreadPoolExecutor(STRIPE_REQUESTS_AT_ONCE) as pool:
        waiters = [pool.submit(ask) for _ in range(STRIPE_REQUESTS_AT_ONCE)]
        assert all(waiting.acquire(timeout=10) for _ in waiters)
        with pytest.raises(PaymentError, match="Too many"):
            ask()
        answer.set()
        assert all(isinstance(waiter.exception(), PaymentError) for waiter in waiters)
    with pytest.raises(PaymentError, match="Timeout|connect|communicating"):  # there is room again
        ask()


def test_payment_page_when_stripe_is_down(fake, place, do, look, stock):
    order_id, product_id = place()
    fake.down = ""
    assert do(order_id, "pay").status_code == 502
    assert look(order_id) == PENDING and stock(product_id) == 0
    fake.down = None
    assert do(order_id, "pay").status_code == 200


def test_unpaid_order_is_not_cancelled_while_stripe_is_down(buy, fake, do, later, look, stock):
    """It could be paid at this very moment."""
    purchase = buy()
    fake.down = ""
    assert do(purchase.id, "cancel").status_code == 502
    later()
    assert look(purchase.id) == PENDING and stock(purchase.product_id) == 0
    fake.down = None
    later()
    assert look(purchase.id) == CANCELLED and stock(purchase.product_id) == 1


def test_order_is_not_cancelled_while_its_payment_page_stays_open(buy, fake, do, look, stock):
    purchase = buy()
    fake.keeps_open = True
    assert do(purchase.id, "cancel").status_code == 502
    assert look(purchase.id) == PENDING and stock(purchase.product_id) == 0


def test_message_is_not_used_up_while_stripe_is_down(buy, fake, tell, look, mails):
    purchase = buy()
    fake.pay(purchase.session)
    fake.down = ""
    message = "checkout.session.completed", purchase.session
    assert tell(*message, event_id="evt_1").status_code >= 500
    assert look(purchase.id) == PENDING and mails() == []
    fake.down = None
    assert tell(*message, event_id="evt_1").status_code == 200
    assert look(purchase.id) == CONFIRMED


def test_refund_waits_until_stripe_is_back(bought, fake, do, later, look, stock):
    fake.down = "refunds"
    assert do(bought.id, "cancel").status_code == 200
    assert look(bought.id) == REFUND_PENDING and stock(bought.product_id) == 1
    fake.down = None
    later()
    assert look(bought.id) == REFUNDED and stock(bought.product_id) == 1


@pytest.mark.parametrize("key_forgotten", [False, True])  # Stripe forgets keys after a day
def test_refund_whose_answer_was_lost_is_not_made_twice(
    bought, fake, do, later, look, key_forgotten
):
    fake.lost = "refunds"
    do(bought.id, "cancel")
    assert look(bought.id) == REFUND_PENDING
    fake.lost = None
    if key_forgotten:
        fake.answers.clear()
    later()
    assert look(bought.id) == REFUNDED and len(fake.refunds) == 1


# ---- Refunds ----


def test_refund_found_to_be_made_already_can_still_fail(bought, fake, do, later, tell, look):
    fake.lost = "refunds"
    do(bought.id, "cancel")
    fake.lost = None
    fake.answers.clear()  # the shop was off for a day, so Stripe forgot the key
    later()
    assert look(bought.id) == REFUNDED
    (refund,) = fake.refunds.values()
    fake.fail_refund(refund)
    assert tell("refund.failed", refund).status_code == 200
    assert look(bought.id) == REFUND_FAILED


def test_slow_refund_finishes_later(bought, fake, do, tell, look):
    fake.refund_status = "pending"
    do(bought.id, "cancel")
    assert look(bought.id) == REFUND_PENDING
    (refund,) = fake.refunds.values()
    refund["status"] = "succeeded"
    assert tell("refund.updated", refund).status_code == 200
    assert look(bought.id) == REFUNDED


def test_refund_that_fails_afterwards_can_be_tried_again(
    client, admin, bought, fake, do, tell, look, mails, stock
):
    do(bought.id, "cancel")
    assert look(bought.id) == REFUNDED
    (refund,) = fake.refunds.values()
    fake.fail_refund(refund)  # days later, the customer's bank sends it back
    for kind in ("refund.updated", "refund.failed"):
        assert tell(kind, refund).status_code == 200
    assert look(bought.id) == REFUND_FAILED
    failed = ("shop@example.com", f"Refund for order #{bought.id} failed")
    assert mails().count(failed) == 1

    retry = f"/admin/orders/{bought.id}/retry-refund"
    assert client.post(retry, headers=admin).status_code == 200
    assert look(bought.id) == REFUNDED
    assert len(fake.refunds) == 2 and fake.given_back(refund["payment_intent"]) == 10000
    assert client.post(retry, headers=admin).status_code == 409  # nothing left to try

    assert tell("refund.failed", refund).status_code == 200  # old news about the first one
    assert look(bought.id) == REFUNDED and stock(bought.product_id) == 1


def test_second_try_at_a_refund_can_fail_too(client, admin, bought, fake, do, tell, look, mails):
    do(bought.id, "cancel")
    (refund,) = fake.refunds.values()
    fake.fail_refund(refund)
    tell("refund.failed", refund)
    fake.refund_status = "failed"
    client.post(f"/admin/orders/{bought.id}/retry-refund", headers=admin)
    assert look(bought.id) == REFUND_FAILED
    assert mails().count(("shop@example.com", f"Refund for order #{bought.id} failed")) == 2


def test_shop_is_told_when_a_refund_keeps_being_refused(
    client, admin, bought, fake, do, later, look, mails
):
    fake.down = "refunds"
    do(bought.id, "cancel")
    for _ in range(6):
        later()
    assert look(bought.id) == REFUND_FAILED
    assert mails().count(("shop@example.com", f"Refund for order #{bought.id} failed")) == 1
    fake.down = None
    client.post(f"/admin/orders/{bought.id}/retry-refund", headers=admin)
    assert look(bought.id) == REFUNDED


# ---- What the owner does on Stripe's own website ----


def test_full_refund_made_at_stripe_is_noticed(bought, fake, do, tell, look, stock):
    payment = bought.session["payment_intent"]
    refund = fake.refund(payment, 10000)
    assert tell("refund.created", refund).status_code == 200
    assert look(bought.id) == REFUNDED and stock(bought.product_id) == 1  # so it is never sent
    assert do(bought.id, "cancel").status_code == 200
    assert stock(bought.product_id) == 1
    assert fake.given_back(payment) == 10000

    fake.fail_refund(refund)
    tell("refund.failed", refund)
    assert look(bought.id) == REFUND_FAILED


def test_cancelling_before_word_of_a_refund_made_at_stripe(bought, fake, do, tell, look):
    refund = fake.refund(bought.session["payment_intent"], 10000)
    do(bought.id, "cancel")
    tell("refund.created", refund)
    assert look(bought.id) == REFUNDED and len(fake.refunds) == 1
    fake.fail_refund(refund)
    tell("refund.failed", refund)
    assert look(bought.id) == REFUND_FAILED


def test_refund_made_at_stripe_is_heard_of_before_the_payment(buy, fake, tell, look):
    """Stripe sends messages in any order. This order must not look paid and ready to send."""
    purchase = buy()
    refund = fake.refund(fake.pay(purchase.session), 10000)
    tell("refund.created", refund, event_id="evt_1")
    assert tell("checkout.session.completed", purchase.session).status_code == 200
    tell("refund.created", refund, event_id="evt_1")  # sent again, in case it was refused
    assert look(purchase.id)[1] == "REFUNDED"


def test_partial_refund_made_at_stripe_changes_nothing(bought, fake, tell, look):
    refund = fake.refund(bought.session["payment_intent"], 1000)
    assert tell("refund.created", refund).status_code == 200
    assert look(bought.id) == CONFIRMED


def test_full_refund_made_at_stripe_in_parts_is_noticed(
    client, admin, bought, fake, tell, look, stock
):
    payment = bought.session["payment_intent"]
    first = fake.refund(payment, 6000)
    tell("refund.created", first)
    assert look(bought.id) == CONFIRMED
    second = fake.refund(payment, 4000)
    tell("refund.created", second)
    assert look(bought.id) == REFUNDED and stock(bought.product_id) == 1  # so it is never sent
    tell("refund.updated", first)
    assert look(bought.id) == REFUNDED

    fake.fail_refund(first)
    tell("refund.failed", first)
    assert look(bought.id) == REFUND_FAILED
    client.post(f"/admin/orders/{bought.id}/retry-refund", headers=admin)
    assert look(bought.id) == REFUNDED and fake.given_back(payment) == 10000


@pytest.mark.parametrize("answer_lost", [False, True])
@pytest.mark.parametrize("failing", ["the part made at Stripe", "the rest made here"])
def test_either_part_of_a_refund_can_fail(
    client, admin, bought, fake, do, later, tell, look, failing, answer_lost
):
    payment = bought.session["payment_intent"]
    fake.refund(payment, 1000)
    fake.lost = "refunds" if answer_lost else None
    do(bought.id, "cancel")
    fake.lost = None
    fake.answers.clear()  # so the next try only hears that everything was given back already
    later()
    assert look(bought.id) == REFUNDED

    part, rest = fake.refunds.values()
    refund = part if failing == "the part made at Stripe" else rest
    fake.fail_refund(refund)
    tell("refund.failed", refund)
    assert look(bought.id) == REFUND_FAILED
    client.post(f"/admin/orders/{bought.id}/retry-refund", headers=admin)
    assert look(bought.id) == REFUNDED and fake.given_back(payment) == 10000


def test_a_part_that_fails_while_the_rest_is_on_its_way(bought, fake, do, tell, look):
    part = fake.refund(bought.session["payment_intent"], 1000)
    fake.refund_status = "pending"
    do(bought.id, "cancel")
    _, rest = fake.refunds.values()
    fake.fail_refund(part)
    tell("refund.failed", part)
    rest["status"] = "succeeded"
    tell("refund.updated", rest)
    assert look(bought.id) == REFUND_FAILED  # the customer is still short


def test_a_part_that_fails_before_the_rest_is_sent(bought, fake, do, later, tell, look):
    payment = bought.session["payment_intent"]
    part = fake.refund(payment, 1000)
    fake.down = "refunds"
    do(bought.id, "cancel")
    fake.down = None
    fake.fail_refund(part)
    tell("refund.failed", part)
    assert look(bought.id) == REFUND_PENDING  # nothing to fix: ours will give back everything
    later()
    assert look(bought.id) == REFUNDED and fake.given_back(payment) == 10000


@pytest.mark.parametrize("state", ["succeeded", "pending"])
@pytest.mark.parametrize("part", [0, 1000])
def test_our_refund_fails_before_we_know_that_it_was_made(
    bought, fake, do, later, tell, look, state, part
):
    payment = bought.session["payment_intent"]
    if part:
        fake.refund(payment, part)
    fake.refund_status = state
    fake.lost = "refunds"
    do(bought.id, "cancel")
    fake.lost = None
    fake.refund_status = "succeeded"
    ours = list(fake.refunds.values())[-1]
    fake.fail_refund(ours)
    tell("refund.failed", ours)
    later()
    assert fake.given_back(payment) == 10000  # and not the stored answer about the failed one
    assert look(bought.id) == REFUNDED


def test_a_finished_part_does_not_finish_the_rest(bought, fake, do, tell, look):
    part = fake.refund(bought.session["payment_intent"], 1000)
    fake.refund_status = "pending"
    do(bought.id, "cancel")
    tell("refund.updated", part)
    assert look(bought.id) == REFUND_PENDING
    rest = list(fake.refunds.values())[-1]
    rest["status"] = "succeeded"
    tell("refund.updated", rest)
    assert look(bought.id) == REFUNDED


def test_news_of_a_slow_part_does_not_undo_a_finished_refund(bought, fake, do, tell, look):
    fake.refund_status = "pending"
    part = fake.refund(bought.session["payment_intent"], 1000)
    fake.refund_status = "succeeded"
    do(bought.id, "cancel")
    tell("refund.updated", part)
    assert look(bought.id) == REFUNDED


def test_cancelling_after_a_partial_refund_gives_back_the_rest(bought, fake, do, later, look):
    payment = bought.session["payment_intent"]
    fake.refund(payment, 1000)
    do(bought.id, "cancel")
    later()
    assert fake.given_back(payment) == 10000
    assert look(bought.id) == REFUNDED


def test_partial_refund_is_not_mistaken_for_the_full_one(bought, fake, do, tell, look):
    partial = fake.refund(bought.session["payment_intent"], 1000)
    fake.down = "refunds"
    do(bought.id, "cancel")  # the full refund has to wait
    fake.down = None
    fake.refund_status = "pending"
    assert tell("refund.updated", partial).status_code == 200
    assert look(bought.id) == REFUND_PENDING


def test_shop_hears_of_a_dispute_once(bought, fake, tell, mails, look):
    dispute = {"id": "dp_1", "object": "dispute"}
    for _ in "ab":
        assert tell("charge.dispute.created", dispute).status_code == 200
    assert mails().count(("shop@example.com", "A customer disputes a payment")) == 1
    assert look(bought.id) == CONFIRMED


# ---- The pretend payment page ----


def test_pretend_payment_page_refuses_a_null_character(client, customer):
    """PostgreSQL can't look for one."""
    assert client.get("/payments/demo/%00", headers=customer).status_code == 422
    body = {"outcome": "pay"}
    assert client.post("/payments/demo/%00", json=body, headers=customer).status_code == 422


def test_pretend_payment_page_is_gone_with_real_payments(client, fake, customer, session_factory):
    asked = []
    engine = session_factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", lambda *args: asked.append(args[2]))
    assert client.get("/payments/demo/cs_test_1", headers=customer).status_code == 404
    assert not [statement for statement in asked if "FROM orders" in statement]
