"""A customer's side of ordering: prices, placing, paying for and cancelling orders."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import ordering, pricing
from ..dependencies import CurrentUser, DbSession, Limit, Page, RecordId, get_or_404
from ..models import Order, OrderItem, Product, User
from ..ratelimit import client_ip
from ..ratelimit import limit as rate_limit
from ..schemas import (
    OrderCreate,
    OrderListResponse,
    OrderResponse,
    PaymentStart,
    QuoteLine,
    QuoteRequest,
    QuoteResponse,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


def _get_own_order(db: DbSession, order_id: int, user: User) -> Order:
    order = get_or_404(db, Order, order_id)
    if order.user_id != user.id:  # the same answer as for a number that doesn't exist
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return order


@router.post("/quote")
def get_quote(body: QuoteRequest, db: DbSession) -> QuoteResponse:
    """Current prices and stock for a cart, and the full cost once a country is given."""
    wanted = pricing.merge_lines(body.items)
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(wanted)))}
    lines = []
    subtotal = Decimal(0)
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        price = product.price if product else Decimal(0)
        subtotal += price * quantity
        lines.append(
            QuoteLine(
                product_id=product_id,
                name=product.name if product else None,
                price=float(price),
                image=next(iter(product.images or []), None) if product else None,
                quantity=quantity,
                available=product.stock if product and product.is_available else 0,
                line_total=float(price * quantity),
            )
        )

    quote = QuoteResponse(
        lines=lines,
        subtotal=float(subtotal),
        shipping_options=[],
        shipping_rate_id=None,
        shipping_amount=None,
        tax_amount=None,
        total=float(subtotal),
    )
    if body.country:
        charges = pricing.charges(
            db,
            country=body.country,
            state=body.state,
            subtotal=subtotal,
            rate_id=body.shipping_rate_id,
        )
        if charges.rate:
            quote.shipping_options = charges.options
            quote.shipping_rate_id = charges.rate.id
            quote.shipping_amount = float(charges.shipping)
            quote.tax_amount = float(charges.tax)
            quote.total = float(subtotal + charges.shipping + charges.tax)
    return quote


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(body: OrderCreate, user: CurrentUser, request: Request, db: DbSession) -> Order:
    """Place an order. Its items are held for a while, waiting for payment."""
    rate_limit(db, "order", client_ip(request), tries=60, minutes=60)
    return ordering.place_order(db, user, body)


@router.get("", response_model=OrderListResponse)
def list_my_orders(
    user: CurrentUser, db: DbSession, page: Page = 1, limit: Limit = 20
) -> dict[str, Any]:
    mine = select(Order).where(Order.user_id == user.id)
    orders: Sequence[Order] = db.scalars(
        mine.options(selectinload(Order.items).selectinload(OrderItem.product))
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(mine.subquery()))
    return {"items": orders, "total": total, "page": page, "limit": limit}


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: RecordId, user: CurrentUser, db: DbSession) -> Order:
    return _get_own_order(db, order_id, user)


@router.post("/{order_id}/pay")
def pay_for_order(order_id: RecordId, user: CurrentUser, db: DbSession) -> PaymentStart:
    rate_limit(db, "pay", str(user.id), tries=30, minutes=15)
    return PaymentStart(url=ordering.start_payment(db, _get_own_order(db, order_id, user)))


@router.post("/{order_id}/check-payment", response_model=OrderResponse)
def check_payment(order_id: RecordId, user: CurrentUser, db: DbSession) -> Order:
    """For the page a customer returns to: finds a payment whose message has not arrived yet."""
    rate_limit(db, "check-payment", str(user.id), tries=100, minutes=15)
    order = _get_own_order(db, order_id, user)
    ordering.check_payment(db, order)
    db.refresh(order)
    return order


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(order_id: RecordId, user: CurrentUser, db: DbSession) -> Order:
    order = _get_own_order(db, order_id, user)
    ordering.cancel_order(db, order)
    db.refresh(order)
    return order
