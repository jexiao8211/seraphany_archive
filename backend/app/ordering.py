"""What happens to an order: placed, paid, sent, cancelled, refunded.

Three rules keep stock and money right:

1. An order's status only changes while its row is locked (lock_order), so two things happening at
   once, such as a payment and a cancellation, take turns.
2. Stock leaves Product.stock when an order is placed and comes back in _cancel, once, guarded by
   Order.holds_stock.
3. The payment provider is never called inside a transaction: commit first. So nothing stays locked,
   and no database connection waits for a slow provider. Look, call, then lock and look again.

Locks are always taken in the same order (user, order, products by id), so they can't deadlock.
"""

import logging
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from . import emails, pricing
from .models import (
    GRACE,
    MANUAL,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    Product,
    Refund,
    RefundStatus,
    User,
    utcnow,
)
from .payments import (
    CURRENCY,
    MIN_TOTAL,
    PaymentError,
    PaymentSession,
    RefundResult,
    UnknownSessionError,
    get_provider,
    payment_mode,
    to_cents,
)
from .schemas import OrderCreate

log = logging.getLogger(__name__)

# How long items are held for someone who hasn't started paying.
RESERVATION = timedelta(minutes=30)
MAX_UNPAID_ORDERS = 3  # or one person could hold the whole shop's stock
MAX_TOTAL = Decimal("99999999.99")  # what the Numeric(10, 2) column can hold
REFUND_CLAIM = timedelta(minutes=5)


def _conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def lock_order(db: Session, order_id: int) -> Order:
    """Re-read an order and hold it until the next commit."""
    return db.scalars(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


# ---- Placing an order ----


def place_order(db: Session, user: User, body: OrderCreate) -> Order:
    if payment_mode() == "off":
        get_provider()  # refuses, so that stock is never held for an order nobody can pay

    # One at a time per customer, so a double click can't pass the two checks below twice.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    key = str(body.checkout_key)
    if existing := db.scalar(select(Order).where(Order.checkout_key == key)):
        if existing.user_id != user.id:
            raise _conflict("Please reload the page and try again")
        return existing
    unpaid = db.scalar(
        select(func.count(Order.id)).where(
            Order.user_id == user.id,
            Order.status == OrderStatus.PENDING,
            Order.expires_at.is_not(None),
        )
    )
    if (unpaid or 0) >= MAX_UNPAID_ORDERS:
        raise _conflict("You have several unpaid orders. Please pay for or cancel one first.")

    wanted = pricing.merge_lines(body.items)
    products = {
        product.id: product
        for product in db.scalars(
            select(Product)
            .where(Product.id.in_(wanted))
            .order_by(Product.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    }
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        if product is None:
            raise _conflict("An item in your cart no longer exists")
        if product.is_available and product.stock >= quantity:
            continue
        if held_by := _find_unpaid_order(db, user, product_id):
            raise _conflict(
                f"Your unpaid order #{held_by} is holding {product.name}. "
                "Pay for that order, or cancel it to order again."
            )
        if not product.is_available or product.stock == 0:
            raise _conflict(f"{product.name} is sold out")
        raise _conflict(f"Only {product.stock} of {product.name} left")

    items = [
        OrderItem(
            product_id=product.id,
            product_name=product.name,
            price=product.price,
            quantity=wanted[product.id],
        )
        for product in products.values()
    ]
    subtotal = sum((item.price * item.quantity for item in items), pricing.ZERO)
    address = body.shipping_address
    charges = pricing.charges(
        db,
        country=address.country,
        state=address.state,
        subtotal=subtotal,
        rate_id=body.shipping_rate_id,
    )
    if charges.rate is None:
        raise _conflict("We don't deliver to that country")
    total = subtotal + charges.shipping + charges.tax
    if total > MAX_TOTAL:
        raise _conflict("Order total is too large")
    if total < MIN_TOTAL:
        raise _conflict(f"The smallest order we can take is ${MIN_TOTAL}")
    if charges.rate.id != body.shipping_rate_id or total != body.expected_total:
        raise _conflict("Prices or delivery have changed. Please check the new total.")

    for item in items:
        products[item.product_id].stock -= item.quantity
    order = Order(
        user=user,
        checkout_key=key,
        items=items,
        subtotal=subtotal,
        shipping_amount=charges.shipping,
        tax_amount=charges.tax,
        total_amount=total,
        shipping_address=address.model_dump(),
        shipping_method=charges.rate.name,
        holds_stock=True,
        expires_at=utcnow() + RESERVATION + GRACE,
        payment_provider=payment_mode(),
    )
    db.add(order)
    try:
        db.commit()
    except IntegrityError:  # another customer sent the same key a moment ago
        db.rollback()
        raise _conflict("Please reload the page and try again") from None
    return order


def _find_unpaid_order(db: Session, user: User, product_id: int) -> int | None:
    return db.scalar(
        select(Order.id)
        .join(OrderItem)
        .where(
            Order.user_id == user.id,
            Order.status == OrderStatus.PENDING,
            Order.holds_stock,
            OrderItem.product_id == product_id,
        )
        .limit(1)
    )


# ---- Paying ----


def _ask_about_page(db: Session, order: Order, *, close: bool = False) -> PaymentSession | None:
    """What the provider says about an order's payment page, if there is one. Can close it first.

    A page that the provider doesn't know is no page: nobody can pay on it.
    """
    session_id = order.payment_session_id
    if session_id is None:
        return None
    provider = get_provider(order.payment_provider)
    db.commit()
    try:
        return provider.close_session(session_id) if close else provider.get_session(session_id)
    except UnknownSessionError as error:
        log.warning("Order %s: %s", order.id, error)
        return None


def start_payment(db: Session, order: Order) -> str:
    """Return the address of the payment page for an order. Forgets all objects loaded before."""
    if order.payment_provider != payment_mode():
        raise _conflict("This order can no longer be paid for. Please order again.")
    provider = get_provider()
    if not order.can_pay:
        raise _conflict("This order can no longer be paid for")
    old_page = order.payment_session_id  # none, or one that the provider may not know
    if session := _ask_about_page(db, order):
        if session.status == "open" and session.url:
            return session.url
        settle(db, session)
        raise _conflict("This order can no longer be paid for")

    # Read everything that the payment page shows, then let go of the database. Unlike a commit,
    # close() leaves the order readable.
    order = db.get_one(
        Order,
        order.id,
        options=[joinedload(Order.user), selectinload(Order.items)],
        populate_existing=True,
    )
    db.close()
    session = provider.open_session(order)
    order = lock_order(db, order.id)
    if order.can_pay and order.payment_session_id in (old_page, session.id):
        order.payment_session_id = session.id
        order.expires_at = session.expires_at + GRACE
        db.commit()
        assert session.url
        return session.url

    # Someone cancelled, or a second click was faster. Leave only one way to pay.
    db.rollback()
    provider.close_session(session.id)
    db.refresh(order)
    if order.can_pay and (winner := _ask_about_page(db, order)) and winner.url:
        return winner.url
    raise _conflict("This order can no longer be paid for")


def settle(db: Session, session: PaymentSession) -> None:
    """Make an order match what the provider says about its payment, and commit.

    Safe to call any number of times, in any order, from the webhook, the return page and the
    clean-up loop.
    """
    order_id = db.scalar(select(Order.id).where(Order.checkout_key == session.reference))
    if session.reference is None or order_id is None:
        log.warning("Payment session %s belongs to no order here", session.id)
        return
    order = lock_order(db, order_id)

    if session.is_paid:
        _settle_paid(db, order, session)
    elif session.status == "expired" and order.payment_session_id == session.id:
        if order.status == OrderStatus.PENDING:
            _cancel(db, order)
    db.commit()


def _settle_paid(db: Session, order: Order, session: PaymentSession) -> None:
    if session.payment_ref is None:
        raise PaymentError(f"Session {session.id} is paid but has no payment")
    if order.payment_ref == session.payment_ref:
        return  # already dealt with
    if db.scalar(select(Refund.id).where(Refund.payment_ref == session.payment_ref)):
        return  # a second payment that is already being given back

    is_right = session.amount == to_cents(order.total_amount) and session.currency == CURRENCY
    if order.payment_ref is None and order.payment_status == PaymentStatus.UNPAID:
        order.payment_ref = session.payment_ref
        order.payment_session_id = session.id
        order.paid_at = utcnow()
        order.payment_status = PaymentStatus.PAID.value
        if order.status == OrderStatus.PENDING and is_right:
            order.status = OrderStatus.CONFIRMED.value
            emails.queue_order_confirmed(db, order)
            return
        # Paid just after it was cancelled, or the wrong amount: the money goes back.
        log.error("Order %s: unexpected payment %s", order.id, session.payment_ref)
        amount = Decimal(session.amount) / 100
        if order.status in (OrderStatus.PENDING, OrderStatus.CANCELLED):
            _cancel(db, order, refund_amount=amount)
        return

    log.error("Order %s was paid twice, refunding %s", order.id, session.payment_ref)
    _queue_refund(db, order, session.payment_ref, Decimal(session.amount) / 100, session.provider)


def check_payment(db: Session, order: Order) -> None:
    """Ask the provider about an unpaid order, in case its message is late or lost."""
    if order.status == OrderStatus.PENDING and (session := _ask_about_page(db, order)):
        settle(db, session)


# ---- Cancelling ----


def _cancel(db: Session, order: Order, refund_amount: Decimal | None = None) -> None:
    """Give the items back to the shop and the money back to the customer. Needs the lock."""
    order.status = OrderStatus.CANCELLED.value
    order.cancelled_at = order.cancelled_at or utcnow()
    if order.holds_stock:
        order.holds_stock = False
        for item in sorted(order.items, key=lambda item: item.product_id):
            db.execute(
                update(Product)
                .where(Product.id == item.product_id)
                .values(stock=Product.stock + item.quantity)
            )
    if order.payment_status == PaymentStatus.PAID:
        order.payment_status = PaymentStatus.REFUND_PENDING.value
        if order.payment_ref:
            _queue_refund(db, order, order.payment_ref, refund_amount or order.total_amount)
    emails.queue_order_cancelled(db, order)


def cancel_order(db: Session, order: Order) -> None:
    """Cancel on request, before the order is sent."""
    closed = order.payment_session_id
    # Close the payment page first, so that nobody pays for a cancelled order. If they just did,
    # this confirms the order and the lines below cancel it with a refund.
    if order.status == OrderStatus.PENDING and (page := _ask_about_page(db, order, close=True)):
        settle(db, page)
    order = lock_order(db, order.id)
    if order.status == OrderStatus.PENDING and order.payment_session_id != closed:
        db.rollback()  # the page was made while this waited for the lock: close it too
        return cancel_order(db, order)
    if order.can_cancel:
        _cancel(db, order)
    elif order.status != OrderStatus.CANCELLED:
        raise _conflict("This order has already been sent, so it can't be cancelled")
    db.commit()
    send_refunds(db, order.id)


def release_expired(db: Session) -> int:
    """Cancel unpaid orders whose time is up. Returns how many were looked at."""
    ids = db.scalars(
        select(Order.id)
        .where(Order.status == OrderStatus.PENDING, Order.expires_at < utcnow())
        .order_by(Order.id)
        .limit(100)
    ).all()
    db.commit()
    for order_id in ids:
        try:
            _release(db, order_id)
        except (PaymentError, HTTPException) as error:
            db.rollback()
            log.warning("Order %s not released: %s", order_id, error)
    return len(ids)


def _release(db: Session, order_id: int) -> None:
    if page := _ask_about_page(db, db.get_one(Order, order_id), close=True):
        settle(db, page)
    order = lock_order(db, order_id)
    # Everything may have changed while the provider was asked.
    if order.status == OrderStatus.PENDING and order.expires_at and order.expires_at < utcnow():
        _cancel(db, order)
    db.commit()


# ---- Refunds ----


def _queue_refund(
    db: Session, order: Order, payment_ref: str, amount: Decimal, provider: str | None = None
) -> Refund:
    refund = Refund(
        order=order,
        provider=provider or order.payment_provider or "",
        payment_ref=payment_ref,
        amount=amount,
    )
    db.add(refund)
    return refund


def send_refunds(db: Session, order_id: int | None = None) -> int:
    """Pass queued refunds to the provider. Returns how many were tried."""
    tried = 0
    while refund := _claim_refund(db, order_id):
        tried += 1
        refund_id, attempts, provider = refund.id, refund.attempts, refund.provider
        # The same key always gives the same refund, so trying again can't pay twice.
        payment_ref, key = refund.payment_ref, f"refund-{refund.payment_ref}-{refund.round}"
        db.commit()
        try:
            result = get_provider(provider).refund(payment_ref, key)
        except (PaymentError, HTTPException) as error:
            log.warning("Refund %s not accepted: %s", refund_id, error)
            _note_refund_problem(db, refund_id, str(error), give_up=attempts >= 5)
        else:
            record_refund(db, result, is_ours=True)
    return tried


def _claim_refund(db: Session, order_id: int | None) -> Refund | None:
    """Take one refund that is due. Others skip it until the claim runs out."""
    query = select(Refund).where(
        Refund.status == RefundStatus.QUEUED, Refund.next_attempt_at <= utcnow()
    )
    if order_id is not None:
        query = query.where(Refund.order_id == order_id)
    refund = db.scalar(query.order_by(Refund.id).limit(1).with_for_update(skip_locked=True))
    if refund:
        refund.attempts += 1
        refund.next_attempt_at = utcnow() + REFUND_CLAIM * refund.attempts
        db.commit()
    return refund


def _lock_refund(db: Session, refund_id: int) -> tuple[Order, Refund]:
    order = lock_order(db, db.get_one(Refund, refund_id).order_id)
    refund = db.get_one(Refund, refund_id, populate_existing=True)
    return order, refund


def _note_refund_problem(db: Session, refund_id: int, error: str, *, give_up: bool) -> None:
    order, refund = _lock_refund(db, refund_id)
    refund.error = error
    if give_up and refund.status == RefundStatus.QUEUED:
        _fail_refund(db, order, refund, error)
    db.commit()


def _fail_refund(db: Session, order: Order, refund: Refund, reason: str) -> None:
    refund.status = RefundStatus.FAILED.value
    refund.error = reason
    if order.payment_ref == refund.payment_ref:
        order.payment_status = PaymentStatus.REFUND_FAILED.value
    emails.queue_refund_failed(db, order, reason)


def record_refund(db: Session, result: RefundResult, *, is_ours: bool = False) -> None:
    """Make our refund match the provider's, and commit. Safe to repeat.

    is_ours: it is the answer to our own request, not news about some refund of the same payment.
    News is judged by the total given back, because a payment can be refunded in several parts.
    """
    refund_id = db.scalar(select(Refund.id).where(Refund.payment_ref == result.payment_ref))
    if refund_id is None:
        _record_outside_refund(db, result)
        return
    order, refund = _lock_refund(db, refund_id)
    if not is_ours:
        all_given_back = result.total >= to_cents(refund.amount)
        if all_given_back == (result.state == "failed"):
            db.commit()
            return
        if result.state == "failed" and refund.status == RefundStatus.QUEUED:
            # Perhaps this was ours, and the answer got lost. Trying again with the same key would
            # repeat that answer. A new one gives back whatever is missing.
            refund.round += 1
            db.commit()
            return
    is_finished = refund.status == RefundStatus.SUCCEEDED or (
        refund.status == RefundStatus.FAILED and refund.provider_refund_id == result.id
    )
    if result.state == "processing" and is_finished:
        db.commit()  # old news: a later message was faster
        return
    refund.provider_refund_id = result.id
    if result.state == "failed":
        if refund.status != RefundStatus.FAILED:
            _fail_refund(db, order, refund, result.error or "refused by the payment provider")
    else:
        done = result.state == "succeeded"
        refund.status = (RefundStatus.SUCCEEDED if done else RefundStatus.PROCESSING).value
        refund.error = None
        if order.payment_ref == refund.payment_ref:
            order.payment_status = (
                PaymentStatus.REFUNDED if done else PaymentStatus.REFUND_PENDING
            ).value
    db.commit()


def _record_outside_refund(db: Session, result: RefundResult) -> None:
    """A refund made on the provider's own website, not through an order here."""
    order_id = db.scalar(select(Order.id).where(Order.payment_ref == result.payment_ref))
    if order_id is None or result.payment_ref is None:
        return
    order = lock_order(db, order_id)
    if db.scalar(select(Refund.id).where(Refund.payment_ref == result.payment_ref)):
        record_refund(db, result)  # recorded while this waited for the lock
        return
    if result.state == "failed" or result.total < to_cents(order.total_amount):
        log.info("Order %s: partial or failed refund made outside the shop", order_id)
    else:
        refund = _queue_refund(db, order, result.payment_ref, order.total_amount)
        refund.provider_refund_id = result.id
        refund.status = RefundStatus.SUCCEEDED.value
        order.payment_status = PaymentStatus.REFUNDED.value
        if order.can_cancel:  # or it would still be sent
            _cancel(db, order)
    db.commit()


def retry_refund(db: Session, order: Order) -> None:
    """An admin's second try at a refund that failed."""
    order = lock_order(db, order.id)
    failed = db.scalars(
        select(Refund).where(Refund.order_id == order.id, Refund.status == RefundStatus.FAILED)
    ).all()
    if not failed:
        db.rollback()
        raise _conflict("This order has no failed refund")
    for refund in failed:
        refund.status = RefundStatus.QUEUED.value
        refund.round += 1
        refund.attempts = 0
        refund.next_attempt_at = utcnow()
        refund.provider_refund_id = None
        if order.payment_ref == refund.payment_ref:
            order.payment_status = PaymentStatus.REFUND_PENDING.value
    db.commit()
    send_refunds(db, order.id)


# ---- What an admin does ----


def mark_refunded(db: Session, order: Order) -> None:
    """An admin's word that they gave back money that came outside the website."""
    order = lock_order(db, order.id)
    if not order.needs_manual_refund:
        db.rollback()
        raise _conflict("This order has nothing to pay back by hand")
    order.payment_status = PaymentStatus.REFUNDED.value
    db.commit()


def mark_paid(db: Session, order: Order) -> None:
    """For money that arrived some other way, such as cash or a bank transfer."""
    if order.status == OrderStatus.PENDING:
        session = _ask_about_page(db, order)
        if session and session.is_paid:
            settle(db, session)
            return
    order = lock_order(db, order.id)
    if not order.can_mark_paid:
        db.rollback()
        raise _conflict("Only an unpaid order can be marked as paid")
    order_id, provider, page = order.id, order.payment_provider, order.payment_session_id
    order.payment_status = PaymentStatus.PAID.value
    order.payment_provider = MANUAL
    order.paid_at = utcnow()
    if order.status == OrderStatus.PENDING:
        order.status = OrderStatus.CONFIRMED.value
        emails.queue_order_confirmed(db, order)
    db.commit()

    # Only now close the payment page. The provider reports a closed page as run out, which would
    # cancel an order that is not yet known to be paid.
    if page:
        try:
            settle(db, get_provider(provider).close_session(page))
        except (PaymentError, HTTPException) as error:
            db.rollback()
            log.warning("Order %s: payment page not closed: %s", order_id, error)
    send_refunds(db, order_id)  # if someone paid on the page after all


def ship_order(db: Session, order: Order, carrier: str, tracking_number: str) -> None:
    """Mark as sent, or correct the tracking of an order that already was."""
    order = lock_order(db, order.id)
    if order.status not in (OrderStatus.CONFIRMED, OrderStatus.SHIPPED):
        db.rollback()
        raise _conflict("Only a confirmed order can be shipped")
    order.carrier = carrier or None
    order.tracking_number = tracking_number or None
    if order.status == OrderStatus.CONFIRMED:
        order.status = OrderStatus.SHIPPED.value
        order.shipped_at = utcnow()
        emails.queue_order_shipped(db, order)
    db.commit()


def deliver_order(db: Session, order: Order) -> None:
    order = lock_order(db, order.id)
    if order.status != OrderStatus.SHIPPED:
        db.rollback()
        raise _conflict("Only a shipped order can be marked as delivered")
    order.status = OrderStatus.DELIVERED.value
    order.delivered_at = utcnow()
    db.commit()
