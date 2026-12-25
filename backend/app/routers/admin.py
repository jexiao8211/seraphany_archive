"""The admin's side of orders and accounts."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import selectinload

from .. import ordering
from ..dependencies import (
    AdminUser,
    DbSession,
    Limit,
    Page,
    RecordId,
    SearchText,
    fetch_page,
    get_admin_user,
    get_or_404,
)
from ..models import (
    ContactMessage,
    Email,
    EmailStatus,
    Order,
    OrderStatus,
    Refund,
    RefundStatus,
    User,
    utcnow,
)
from ..schemas import (
    MAX_INT,
    AdminOrderResponse,
    AdminStatusUpdate,
    AdminSummary,
    ListPage,
    ShipOrder,
    UserResponse,
)

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(get_admin_user)])


# A refund that failed, or that an admin has to pay by hand.
OWES_MONEY = or_(
    Order.refunds.any(Refund.status == RefundStatus.FAILED),
    Order.needs_manual_refund,
)


def _is_person(text: str) -> ColumnElement[bool]:
    """Whether the text is part of someone's name or email."""
    full_name = User.first_name + " " + User.last_name
    return or_(
        User.email.icontains(text, autoescape=True), full_name.icontains(text, autoescape=True)
    )


@router.get("/summary")
def get_summary(db: DbSession) -> AdminSummary:
    def count(model: type[Order | ContactMessage | Email], condition: Any) -> int:
        return db.scalar(select(func.count()).select_from(model).where(condition)) or 0

    return AdminSummary(
        orders_to_ship=count(Order, Order.status == OrderStatus.CONFIRMED),
        refunds_to_fix=count(Order, OWES_MONEY),
        new_messages=count(ContactMessage, ContactMessage.is_done.is_(False)),
        failed_emails=count(Email, Email.status == EmailStatus.FAILED),
    )


@router.post("/emails/retry", status_code=status.HTTP_204_NO_CONTENT)
def retry_emails(db: DbSession) -> None:
    """Send the mails that were given up on, once the mail server works again."""
    again = {"status": EmailStatus.QUEUED, "attempts": 0, "next_attempt_at": utcnow()}
    db.execute(update(Email).where(Email.status == EmailStatus.FAILED).values(again))
    db.commit()


# ---- Orders ----


@router.get("/orders", response_model=ListPage[AdminOrderResponse])
def list_orders(
    db: DbSession,
    page: Page = 1,
    limit: Limit = 24,
    status: OrderStatus | None = None,
    refund_problems: bool = False,
    search: SearchText = "",
) -> dict[str, Any]:
    """Search looks for an order number, or part of the customer's name or email."""
    query = select(Order).join(Order.user)
    if status:
        query = query.where(Order.status == status)
    if refund_problems:
        query = query.where(OWES_MONEY)
    if search:
        matches = [_is_person(search)]
        number = search.removeprefix("#")
        if number.isascii() and number.isdigit() and int(number) <= MAX_INT:
            matches.append(Order.id == int(number))
        query = query.where(or_(*matches))
    query = query.options(
        selectinload(Order.user), selectinload(Order.items), selectinload(Order.refunds)
    ).order_by(Order.created_at.desc(), Order.id.desc())
    return fetch_page(db, query, page, limit)


@router.get("/orders/{order_id}", response_model=AdminOrderResponse)
def get_order(order_id: RecordId, db: DbSession) -> Order:
    return get_or_404(db, Order, order_id)


@router.post("/orders/{order_id}/mark-paid", response_model=AdminOrderResponse)
def mark_paid(order_id: RecordId, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.mark_paid(db, order)
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/ship", response_model=AdminOrderResponse)
def ship_order(order_id: RecordId, body: ShipOrder, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.ship_order(db, order, body.carrier, body.tracking_number)
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/deliver", response_model=AdminOrderResponse)
def deliver_order(order_id: RecordId, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.deliver_order(db, order)
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/cancel", response_model=AdminOrderResponse)
def cancel_order(order_id: RecordId, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.cancel_order(db, order)
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/retry-refund", response_model=AdminOrderResponse)
def retry_refund(order_id: RecordId, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.retry_refund(db, order)
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/mark-refunded", response_model=AdminOrderResponse)
def mark_refunded(order_id: RecordId, db: DbSession) -> Order:
    order = get_or_404(db, Order, order_id)
    ordering.mark_refunded(db, order)
    db.refresh(order)
    return order


# ---- Accounts ----


@router.get("/users", response_model=ListPage[UserResponse])
def list_users(
    db: DbSession, page: Page = 1, limit: Limit = 24, search: SearchText = ""
) -> dict[str, Any]:
    query = select(User).order_by(User.created_at.desc(), User.id.desc())
    if search:
        query = query.where(_is_person(search))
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
