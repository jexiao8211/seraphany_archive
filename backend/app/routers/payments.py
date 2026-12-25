"""Messages from Stripe, and the pretend payment page."""

from typing import Annotated

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import emails, ordering
from ..config import settings
from ..dependencies import CurrentUser, DbSession
from ..models import Order, PaymentEvent, User
from ..payments import DemoProvider, get_provider, payment_mode
from ..schemas import DemoPayment, OrderResponse, text

router = APIRouter(prefix="/payments", tags=["Payments"])


async def _raw_body(request: Request) -> bytes:
    return await request.body()  # the signature covers the exact bytes


@router.post("/webhook", include_in_schema=False)
def receive_webhook(
    request: Request, body: Annotated[bytes, Depends(_raw_body)], db: DbSession
) -> None:
    """Stripe reports payments and refunds here.

    The message only says that something changed. What it now is gets asked again, so messages that
    arrive late, twice or in the wrong order do no harm. An error makes Stripe send it again.
    """
    if not (settings.stripe_secret_key and settings.stripe_webhook_secret):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    try:
        event = stripe.Webhook.construct_event(
            body,
            request.headers.get("stripe-signature", ""),
            settings.stripe_webhook_secret.get_secret_value(),
        )
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bad signature") from None

    # Ask Stripe everything before the database is used, so that no connection waits for it.
    provider = get_provider("stripe")
    subject: str = getattr(event.data.object, "id", "")
    session = refund = None
    if event.type.startswith("checkout.session."):
        session = provider.get_session(subject)
    elif event.type.startswith("refund."):
        refund = provider.get_refund(subject)
        session = provider.find_session(refund.payment_ref) if refund.payment_ref else None

    if refund and session:
        ordering.settle(db, session)  # the news of the payment itself may still be on its way

    db.add(PaymentEvent(id=event.id, type=event.type))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return  # already dealt with

    if refund:
        ordering.record_refund(db, refund)
    elif session:
        ordering.settle(db, session)
    elif event.type == "charge.dispute.created":
        emails.queue(
            db,
            settings.shop_email,
            "A customer disputes a payment",
            "Answer it in your Stripe dashboard before the deadline shown there.",
            dedupe_key=f"dispute-{subject}"[:100],
        )
    db.commit()
    ordering.send_refunds(db)


SessionId = Annotated[str, text(255)]


def _demo_order(db: DbSession, session_id: str, user: User) -> Order:
    order = None
    if payment_mode() == "demo":
        order = db.scalar(select(Order).where(Order.payment_session_id == session_id))
    if order is None or order.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found")
    return order


@router.get("/demo/{session_id}", response_model=OrderResponse)
def get_demo_payment(session_id: SessionId, user: CurrentUser, db: DbSession) -> Order:
    return _demo_order(db, session_id, user)


@router.post("/demo/{session_id}", response_model=OrderResponse)
def finish_demo_payment(
    session_id: SessionId, body: DemoPayment, user: CurrentUser, db: DbSession
) -> Order:
    """The Pay and Decline buttons of the pretend payment page. Exists only in DEBUG."""
    order = _demo_order(db, session_id, user)
    if body.outcome == "decline":
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Your card was declined")
    if not order.can_pay:
        raise HTTPException(status.HTTP_409_CONFLICT, "This order can no longer be paid for")
    ordering.settle(db, DemoProvider().pay_session(session_id, order.total_amount))
    ordering.send_refunds(db, order.id)
    db.refresh(order)
    return order
