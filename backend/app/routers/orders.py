"""Placing, viewing and cancelling orders."""

from collections.abc import Sequence
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..dependencies import CurrentUser, DbSession, RecordId, get_admin_user, get_or_404
from ..models import Order, OrderItem, OrderStatus, Product, User
from ..schemas import (
    OrderCancelResponse,
    OrderCreate,
    OrderResponse,
    OrderStatusResponse,
    OrderStatusUpdate,
)

router = APIRouter(prefix="/orders", tags=["Orders"])

CANCELLABLE = (OrderStatus.PENDING, OrderStatus.CONFIRMED)
MAX_TOTAL = Decimal("99999999.99")  # what the Numeric(10, 2) column can hold


def _get_own_order(db: DbSession, order_id: int, user: User) -> Order:
    order = get_or_404(db, Order, order_id)
    if order.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied. This is not your order.")
    return order


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(body: OrderCreate, user: CurrentUser, db: DbSession) -> Order:
    items = []
    for line in body.items:
        product = db.get(Product, line.product_id)
        if product is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f"Product with ID {line.product_id} not found"
            )
        if not product.is_available:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f"Product {product.name} is not available"
            )
        items.append(
            OrderItem(
                product_id=product.id,
                quantity=line.quantity,
                price=product.price,
                product_name=product.name,
            )
        )

    total = sum((item.price * item.quantity for item in items), Decimal(0))
    if total > MAX_TOTAL:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Order total is too large")

    order = Order(
        user_id=user.id,
        total_amount=total,
        shipping_address=body.shipping_address.model_dump(),
        items=items,
    )
    db.add(order)
    db.commit()
    return order


@router.get("", response_model=list[OrderResponse])
def list_my_orders(user: CurrentUser, db: DbSession) -> Sequence[Order]:
    return db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc(), Order.id.desc())
    ).all()


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: RecordId, user: CurrentUser, db: DbSession) -> Order:
    return _get_own_order(db, order_id, user)


@router.put("/{order_id}/status", dependencies=[Depends(get_admin_user)])
def update_order_status(
    order_id: RecordId, body: OrderStatusUpdate, db: DbSession
) -> OrderStatusResponse:
    """Move any order to any status (admin only)."""
    order = get_or_404(db, Order, order_id)
    order.status = body.status.value
    db.commit()
    return OrderStatusResponse(
        message="Order status updated successfully", order_id=order.id, new_status=body.status
    )


@router.post("/{order_id}/cancel")
def cancel_order(order_id: RecordId, user: CurrentUser, db: DbSession) -> OrderCancelResponse:
    """Cancel your own order, up until it ships."""
    order = _get_own_order(db, order_id, user)
    if order.status not in CANCELLABLE:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Cannot cancel order with status: {order.status}"
        )
    order.status = OrderStatus.CANCELLED.value
    db.commit()
    return OrderCancelResponse(
        message="Order cancelled successfully", order_id=order.id, status=OrderStatus.CANCELLED
    )
