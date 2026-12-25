"""Payment providers: Stripe, and a free pretend one for development.

Nothing here touches the database. ordering.py decides what a payment means for an order.
"""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, Protocol

import stripe
from fastapi import HTTPException, status

from .config import settings
from .models import Order, utcnow

if TYPE_CHECKING:
    from stripe.params.checkout import SessionCreateParams, SessionCreateParamsLineItem

CURRENCY = "usd"
MIN_TOTAL = Decimal("0.50")  # Stripe takes no smaller card payment in dollars
# Stripe's shortest allowed time is 30 minutes. One more covers a slow request.
PAYMENT_WINDOW = timedelta(minutes=31)
STRIPE_TIMEOUT = 10  # seconds. Someone is looking at a page that doesn't load meanwhile.
STRIPE_REQUESTS_AT_ONCE = 10  # well below database.REQUESTS_AT_ONCE

SessionState = Literal["open", "complete", "expired"]
RefundState = Literal["processing", "succeeded", "failed"]


class PaymentError(Exception):
    """The provider refused, or could not be reached. The message is for logs and admins."""


class UnknownSessionError(PaymentError):
    """The provider has no such payment page, for instance because it was made with test keys."""


@dataclass(frozen=True)
class PaymentSession:
    """One attempt to pay for one order, as the provider sees it now."""

    provider: str
    id: str
    reference: str | None  # the order's checkout_key
    status: SessionState
    is_paid: bool
    amount: int  # cents
    currency: str
    payment_ref: str | None
    url: str | None
    expires_at: datetime


@dataclass(frozen=True)
class RefundResult:
    id: str | None  # unknown when the provider only says that the money already went back
    payment_ref: str | None
    state: RefundState
    error: str | None = None
    # Cents given back for this payment by all its refunds together. Only get_refund looks it up.
    total: int = 0


class Provider(Protocol):
    name: str

    def open_session(self, order: Order) -> PaymentSession: ...
    def get_session(self, session_id: str) -> PaymentSession: ...

    def close_session(self, session_id: str) -> PaymentSession:
        """Stop a session from being paid. If it already was, the result says so."""
        ...

    def find_session(self, payment_ref: str) -> PaymentSession | None:
        """The session that a payment was made in."""
        ...

    def refund(self, payment_ref: str, key: str) -> RefundResult:
        """Give back everything not given back yet. The same key never does it twice."""
        ...

    def get_refund(self, refund_id: str) -> RefundResult:
        """One refund, with the total given back for its payment.

        It only counts as succeeded once no other refund of that payment is on its way.
        """
        ...


def to_cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_exact())


_stripe_places = threading.BoundedSemaphore(STRIPE_REQUESTS_AT_ONCE)


@contextmanager
def _asking_stripe() -> Iterator[None]:
    """Around every request to Stripe.

    When Stripe hangs, only a few visitors may wait for it, so that the rest of the shop goes on.
    """
    if not _stripe_places.acquire(timeout=1):
        raise PaymentError("Too many requests are waiting for Stripe")
    try:
        yield
    except stripe.StripeError as error:
        raise PaymentError(str(error)) from error
    finally:
        _stripe_places.release()


class StripeProvider:
    name = "stripe"

    def __init__(self, secret_key: str) -> None:
        self.client = stripe.StripeClient(
            secret_key,
            max_network_retries=1,
            http_client=stripe.RequestsClient(timeout=STRIPE_TIMEOUT),
        )

    def open_session(self, order: Order) -> PaymentSession:
        assert order.checkout_key
        extras = [
            (f"Shipping: {order.shipping_method}", order.shipping_amount),
            ("Tax", order.tax_amount),
        ]
        lines: list[SessionCreateParamsLineItem] = [
            _line(item.product_name, item.price, item.quantity) for item in order.items
        ]
        lines += [_line(name, amount) for name, amount in extras if amount]
        order_page = f"{settings.site_url}/orders/{order.id}"
        params: SessionCreateParams = {
            "mode": "payment",
            # Cards are paid or refused at once. Slower methods can take days, and a one-off item
            # can't wait that long.
            "allowed_payment_method_types": ["card"],
            "line_items": lines,
            "client_reference_id": order.checkout_key,
            "customer_email": order.user.email,
            "expires_at": int((utcnow() + PAYMENT_WINDOW).timestamp()),
            "success_url": f"{order_page}?payment=done",
            "cancel_url": order_page,
            "metadata": {"order": str(order.id)},
            "payment_intent_data": {"description": f"Order #{order.id}"},
        }
        with _asking_stripe():
            return _session(self.client.v1.checkout.sessions.create(params))

    def get_session(self, session_id: str) -> PaymentSession:
        with _asking_stripe():
            try:
                return _session(self.client.v1.checkout.sessions.retrieve(session_id))
            except stripe.InvalidRequestError as error:
                if error.code == "resource_missing":
                    raise UnknownSessionError(str(error)) from error
                raise

    def close_session(self, session_id: str) -> PaymentSession:
        with _asking_stripe():
            try:
                return _session(self.client.v1.checkout.sessions.expire(session_id))
            except stripe.InvalidRequestError:
                pass  # no longer open: paid or expired a moment ago, or not known at all
        session = self.get_session(session_id)
        if session.status == "open":
            raise PaymentError("The payment could not be stopped")
        return session

    def find_session(self, payment_ref: str) -> PaymentSession | None:
        with _asking_stripe():
            found = self.client.v1.checkout.sessions.list(
                {"payment_intent": payment_ref, "limit": 1}
            )
            return _session(found.data[0]) if found.data else None

    def refund(self, payment_ref: str, key: str) -> RefundResult:
        with _asking_stripe():
            try:
                # No amount: after a partial refund on Stripe's website, the full one is too much.
                return _refund(
                    self.client.v1.refunds.create(
                        {"payment_intent": payment_ref}, {"idempotency_key": key}
                    )
                )
            except stripe.InvalidRequestError as error:
                if error.code == "charge_already_refunded":  # an earlier try got through after all
                    return RefundResult(None, payment_ref, "succeeded")
                raise

    def get_refund(self, refund_id: str) -> RefundResult:
        with _asking_stripe():
            refund = _refund(self.client.v1.refunds.retrieve(refund_id))
            if refund.payment_ref is None:
                return refund
            same_payment = self.client.v1.refunds.list(
                {"payment_intent": refund.payment_ref, "limit": 100}
            )
            total = 0
            for other in same_payment.auto_paging_iter():
                state = _refund(other).state
                if state != "failed":
                    total += other.amount
                if state == "processing" and refund.state == "succeeded":
                    refund = replace(refund, state="processing")
            return replace(refund, total=total)


def _line(name: str, price: Decimal, quantity: int = 1) -> "SessionCreateParamsLineItem":
    return {
        "quantity": quantity,
        "price_data": {
            "currency": CURRENCY,
            "unit_amount": to_cents(price),
            "product_data": {"name": name},
        },
    }


def _id_of(value: object) -> str | None:
    """Stripe gives a linked object as its id, or whole."""
    return value if isinstance(value, str) or value is None else str(getattr(value, "id", ""))


def _session(session: stripe.checkout.Session) -> PaymentSession:
    states: dict[str | None, SessionState] = {
        "open": "open",
        "complete": "complete",
        "expired": "expired",
    }
    if session.status not in states:
        raise PaymentError(f"Unknown payment session status {session.status!r}")
    return PaymentSession(
        provider="stripe",
        id=session.id,
        reference=session.client_reference_id,
        status=states[session.status],
        is_paid=session.payment_status == "paid",
        amount=session.amount_total or 0,
        currency=session.currency or "",
        payment_ref=_id_of(session.payment_intent),
        url=session.url,
        expires_at=datetime.fromtimestamp(session.expires_at, tz=UTC),
    )


def _refund(refund: stripe.Refund) -> RefundResult:
    states: dict[str | None, RefundState] = {
        "succeeded": "succeeded",
        "failed": "failed",
        "canceled": "failed",
    }
    return RefundResult(
        id=refund.id,
        payment_ref=_id_of(refund.payment_intent),
        state=states.get(refund.status, "processing"),
        error=getattr(refund, "failure_reason", None),
    )


class DemoProvider:
    """Pretends to be a payment company, for trying the shop without one. Needs DEBUG.

    It remembers nothing: a session is open until the demo page or the shop says otherwise.
    """

    name = "demo"

    def open_session(self, order: Order) -> PaymentSession:
        return self.get_session(f"demo-{order.checkout_key}")

    def get_session(self, session_id: str) -> PaymentSession:
        return PaymentSession(
            provider=self.name,
            id=session_id,
            reference=session_id.removeprefix("demo-"),
            status="open",
            is_paid=False,
            amount=0,
            currency=CURRENCY,
            payment_ref=None,
            url=f"{settings.site_url}/demo-payment/{session_id}",
            expires_at=utcnow() + PAYMENT_WINDOW,
        )

    def close_session(self, session_id: str) -> PaymentSession:
        return replace(self.get_session(session_id), status="expired", url=None)

    def pay_session(self, session_id: str, amount: Decimal) -> PaymentSession:
        """What the demo page's Pay button does."""
        return replace(
            self.get_session(session_id),
            status="complete",
            is_paid=True,
            amount=to_cents(amount),
            payment_ref=session_id,
        )

    def find_session(self, payment_ref: str) -> PaymentSession | None:
        return None

    def refund(self, payment_ref: str, key: str) -> RefundResult:
        return RefundResult(f"demo-{key}"[:255], payment_ref, "succeeded")

    def get_refund(self, refund_id: str) -> RefundResult:
        raise PaymentError("Demo refunds finish at once")


def payment_mode() -> Literal["stripe", "demo", "off"]:
    if settings.stripe_secret_key:
        return "stripe"
    return "demo" if settings.debug else "off"


def get_provider(name: str | None = None) -> Provider:
    """The provider for new payments, or the one an existing order was started with.

    Old demo orders can still be cancelled after real payments are switched on.
    """
    name = name or payment_mode()
    if name == "stripe" and settings.stripe_secret_key:
        return StripeProvider(settings.stripe_secret_key.get_secret_value())
    if name == "demo":
        return DemoProvider()
    raise HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE, "The shop is not taking payments at the moment"
    )
