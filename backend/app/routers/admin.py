"""The admin's side of orders and accounts."""

from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import ordering
from ..dependencies import (
    AdminUser,
    DbSession,
    Limit,
    Page,
    RecordId,
    fetch_page,
    get_admin_user,
    get_or_404,
)
from ..models import (
    ContactMessage,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    Refund,
    RefundStatus,
    User,
)
from ..schemas import (
    MAX_INT,
    AdminOrderResponse,
    AdminStatusUpdate,
    AdminSummary,
    ListPage,
    OrderResponse,
    RefundResponse,
    ShipOrder,
    UserResponse,
)
from .products import SearchText

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(get_admin_user)])


# A refund that failed, or that an admin has to pay by hand.
OWES_MONEY = or_(
    exists().where(Refund.order_id == Order.id, Refund.status == RefundStatus.FAILED),
    Order.needs_manual_refund,
)


def _is_person(text: str) -> ColumnElement[bool]:
    """Whether the text is part of someone's name or email."""
    full_name = User.first_name + " " + User.last_name
    return or_(
        User.email.icontains(text, autoescape=True), full_name.icontains(text, autoescape=True)
    )


def _describe(db: Session, orders: Sequence[Order]) -> list[AdminOrderResponse]:
    refunds: dict[int, list[RefundResponse]] = {order.id: [] for order in orders}
    for refund in db.scalars(
        select(Refund).where(Refund.order_id.in_(refunds)).order_by(Refund.id)
    ):
        refunds[refund.order_id].append(RefundResponse.model_validate(refund))
    return [
        AdminOrderResponse(
            **OrderResponse.model_validate(order).model_dump(),
            customer_name=f"{order.user.first_name} {order.user.last_name}",
            customer_email=order.user.email,
            payment_provider=order.payment_provider,
            payment_ref=order.payment_ref,
            can_mark_paid=order.can_mark_paid,
            needs_manual_refund=order.needs_manual_refund,
            refunds=refunds[order.id],
        )
        for order in orders
    ]


def _describe_one(db: Session, order: Order) -> AdminOrderResponse:
    db.refresh(order)
    return _describe(db, [order])[0]


@router.get("/summary")
def get_summary(db: DbSession) -> AdminSummary:
    def count(model: type[Order] | type[ContactMessage], condition: Any) -> int:
        return db.scalar(select(func.count()).select_from(model).where(condition)) or 0

    return AdminSummary(
        orders_to_ship=count(Order, Order.status == OrderStatus.CONFIRMED),
        refunds_to_fix=count(Order, OWES_MONEY),
        new_messages=count(ContactMessage, ContactMessage.is_done.is_(False)),
    )


# ---- Orders ----


@router.get("/orders", response_model=ListPage[AdminOrderResponse])
def list_orders(
    db: DbSession,
    page: Page = 1,
    limit: Limit = 24,
    status: OrderStatus | None = None,
    payment_status: PaymentStatus | None = None,
    refund_problems: bool = False,
    search: SearchText = None,
) -> dict[str, Any]:
    """Search looks for an order number, or part of the customer's name or email."""
    query = select(Order).join(Order.user)
    if status:
        query = query.where(Order.status == status)
    if payment_status:
        query = query.where(Order.payment_status == payment_status)
    if refund_problems:
        query = query.where(OWES_MONEY)
    if text := (search or "").strip():
        matches = [_is_person(text)]
        number = text.removeprefix("#")
        if number.isascii() and number.isdigit() and int(number) <= MAX_INT:
            matches.append(Order.id == int(number))
        query = query.where(or_(*matches))
    query = query.options(
        selectinload(Order.user), selectinload(Order.items).selectinload(OrderItem.product)
    ).order_by(Order.created_at.desc(), Order.id.desc())
    found = fetch_page(db, query, page, limit)
    return found | {"items": _describe(db, found["items"])}


@router.get("/orders/{order_id}")
def get_order(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    return _describe_one(db, get_or_404(db, Order, order_id))


@router.post("/orders/{order_id}/mark-paid")
def mark_paid(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.mark_paid(db, order)
    return _describe_one(db, order)


@router.post("/orders/{order_id}/ship")
def ship_order(order_id: RecordId, body: ShipOrder, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.ship_order(db, order, body.carrier, body.tracking_number)
    return _describe_one(db, order)


@router.post("/orders/{order_id}/deliver")
def deliver_order(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.deliver_order(db, order)
    return _describe_one(db, order)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.cancel_order(db, order)
    return _describe_one(db, order)


@router.post("/orders/{order_id}/retry-refund")
def retry_refund(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.retry_refund(db, order)
    return _describe_one(db, order)


@router.post("/orders/{order_id}/mark-refunded")
def mark_refunded(order_id: RecordId, db: DbSession) -> AdminOrderResponse:
    order = get_or_404(db, Order, order_id)
    ordering.mark_refunded(db, order)
    return _describe_one(db, order)


# ---- Accounts ----


@router.get("/users", response_model=ListPage[UserResponse])
def list_users(
    db: DbSession, page: Page = 1, limit: Limit = 24, search: SearchText = None
) -> dict[str, Any]:
    query = select(User).order_by(User.created_at.desc(), User.id.desc())
    if text := (search or "").strip():
        query = query.where(_is_person(text))
    return fetch_page(db, query, page, limit)


@router.put("/users/{user_id}/admin-status", response_model=UserResponse)
def update_admin_status(
    user_id: RecordId, body: AdminStatusUpdate, admin: AdminUser, db: DbSession
) -> User:
    if user_id == admin.id and not body.is_admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot remove your own admin status")
    # One change at a time, or two admins could remove each other and leave none.
    db.scalars(select(User).where(User.is_admin).order_by(User.id).with_for_update()).all()
    db.refresh(admin)
    if not admin.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    user = get_or_404(db, User, user_id)
    user.is_admin = body.is_admin
    db.commit()
    return user
