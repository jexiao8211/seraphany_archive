"""SQLAlchemy models."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Any
from urllib.parse import quote

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from sqlalchemy.types import TypeDecorator


def utcnow() -> datetime:
    return datetime.now(UTC)


class JSONText(TypeDecorator[Any]):
    """A Text column holding JSON, read and written as plain Python values."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        return None if value is None else json.dumps(value)

    def process_result_value(self, value: str | None, dialect: Dialect) -> Any:
        return json.loads(value) if value else None


class UTCDateTime(TypeDecorator[datetime]):
    """A time that always comes back with its timezone. SQLite, used by the tests, drops it."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


Money = Numeric(10, 2)


class Base(DeclarativeBase):
    pass


class OrderStatus(StrEnum):
    PENDING = "PENDING"  # waiting for payment, stock is held
    CONFIRMED = "CONFIRMED"  # paid, waiting to be sent
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class PaymentStatus(StrEnum):
    UNPAID = "UNPAID"
    PAID = "PAID"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"
    REFUND_FAILED = "REFUND_FAILED"


class RefundStatus(StrEnum):
    QUEUED = "QUEUED"  # not accepted by the payment provider yet
    PROCESSING = "PROCESSING"  # accepted, the money is on its way
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"  # needs a person: an admin can try again


class EmailStatus(StrEnum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    LOGGED = "LOGGED"  # no mail server is set up, so it was only recorded
    FAILED = "FAILED"


class MessageTopic(StrEnum):
    GENERAL = "general"
    RENTAL = "rental"
    APPOINTMENT = "appointment"


class TimestampMixin:
    created_at: Mapped[datetime | None] = mapped_column(UTCDateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), onupdate=func.now()
    )


# ---- Accounts ----


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]
    first_name: Mapped[str]
    last_name: Mapped[str]
    password: Mapped[str]  # hashed, see auth.hash_password
    is_admin: Mapped[bool] = mapped_column(default=False)

    orders: Mapped[list["Order"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


# ALICE@example.com and alice@example.com are one person.
Index("ix_users_email_lower", func.lower(User.email), unique=True)


class LoginSession(Base):
    """A logged-in browser. The cookie holds a random token; only its hash is stored here."""

    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class PasswordReset(Base):
    __tablename__ = "password_resets"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class RateLimit(Base):
    """How often something was tried in one time window. The window is part of the key."""

    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    count: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


# ---- Catalogue ----


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("stock >= 0", name="ck_products_stock"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Money)
    category: Mapped[str]
    images: Mapped[list[str] | None] = mapped_column(JSONText)
    # How many can be bought now. Unpaid orders have already taken theirs out.
    stock: Mapped[int] = mapped_column(default=1, server_default="1")
    # False means an admin removed it: hidden from the shop, still shown on old links as sold out.
    is_available: Mapped[bool] = mapped_column(default=True)


# ---- Shipping and tax ----


class ShippingRate(Base):
    """One delivery choice. No countries means every country that no other rate names."""

    __tablename__ = "shipping_rates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    countries: Mapped[list[str]] = mapped_column(JSONText)
    price: Mapped[Decimal] = mapped_column(Money)
    free_over: Mapped[Decimal | None] = mapped_column(Money)
    min_days: Mapped[int | None]
    max_days: Mapped[int | None]
    is_active: Mapped[bool] = mapped_column(default=True)


class TaxRate(Base):
    """Tax for a country, or for one of its states. The state's rate replaces the country's."""

    __tablename__ = "tax_rates"
    __table_args__ = (UniqueConstraint("country", "state", name="uq_tax_rates_place"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    country: Mapped[str] = mapped_column(String(2))
    state: Mapped[str] = mapped_column(String(100), default="")  # empty: the whole country
    percent: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    applies_to_shipping: Mapped[bool] = mapped_column(default=False)


# ---- Orders ----


MANUAL = "manual"  # the payment provider of an order that an admin marked as paid
# Time for word of a last-second payment to arrive before the items are released.
GRACE = timedelta(minutes=5)


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_user_id_created_at", "user_id", "created_at"),
        Index("ix_orders_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Made by the checkout page. Sending the same one again returns the same order.
    checkout_key: Mapped[str | None] = mapped_column(String(36), unique=True)

    subtotal: Mapped[Decimal] = mapped_column(Money)
    shipping_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    tax_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    total_amount: Mapped[Decimal] = mapped_column(Money)

    status: Mapped[str] = mapped_column(default=OrderStatus.PENDING.value)
    shipping_address: Mapped[dict[str, str] | None] = mapped_column(JSONText)
    shipping_method: Mapped[str | None] = mapped_column(String(100))
    # Whether this order's items are out of Product.stock. Orders from before stock existed are not.
    holds_stock: Mapped[bool] = mapped_column(default=True)
    # When an unpaid order gives its items back.
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    payment_status: Mapped[str] = mapped_column(default=PaymentStatus.UNPAID.value)
    payment_provider: Mapped[str | None] = mapped_column(String(20))
    payment_session_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    payment_ref: Mapped[str | None] = mapped_column(String(255))  # what a refund needs
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    carrier: Mapped[str | None] = mapped_column(String(50))
    tracking_number: Mapped[str | None] = mapped_column(String(100))
    shipped_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id"
    )
    refunds: Mapped[list["Refund"]] = relationship(viewonly=True, order_by="Refund.id")

    @property
    def customer_name(self) -> str:
        return f"{self.user.first_name} {self.user.last_name}"

    @property
    def customer_email(self) -> str:
        return self.user.email

    @property
    def pay_until(self) -> datetime | None:
        """When paying stops. The items are held a little longer."""
        return self.expires_at - GRACE if self.expires_at else None

    @property
    def can_pay(self) -> bool:
        return (
            self.status == OrderStatus.PENDING
            and self.holds_stock
            and self.pay_until is not None
            and self.pay_until > utcnow()
        )

    @property
    def can_cancel(self) -> bool:
        return self.status in (OrderStatus.PENDING, OrderStatus.CONFIRMED)

    @property
    def can_mark_paid(self) -> bool:
        return self.payment_status == PaymentStatus.UNPAID and self.status != OrderStatus.CANCELLED

    @hybrid_property
    def needs_manual_refund(self) -> bool:
        """The money came outside the website, so an admin has to give it back. Works in SQL too."""
        return (self.payment_provider == MANUAL) & (
            self.payment_status == PaymentStatus.REFUND_PENDING
        )

    @property
    def tracking_url(self) -> str | None:
        prefix = TRACKING_PAGES.get(self.carrier or "")
        return prefix + quote(self.tracking_number) if prefix and self.tracking_number else None


# Carriers an admin can pick, with the page that follows a parcel. The addresses come from
# github.com/jkeen/tracking_number_data; try one real number of each before relying on them.
TRACKING_PAGES = {
    "USPS": "https://tools.usps.com/go/TrackConfirmAction?tLabels=",
    "UPS": "https://wwwapps.ups.com/WebTracking/track?track=yes&trackNums=",
    "FedEx": "https://www.fedex.com/apps/fedextrack/?tracknumbers=",
    "DHL": "https://www.dhl.com/en/express/tracking.html?brand=DHL&AWB=",
}


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        Index("ix_order_items_order_id", "order_id"),
        Index("ix_order_items_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    # Copied from the product so later edits do not rewrite past orders.
    price: Mapped[Decimal] = mapped_column(Money)
    product_name: Mapped[str]

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined", innerjoin=True)

    @property
    def image(self) -> str | None:
        return next(iter(self.product.images or []), None)


# ---- Payments ----


class PaymentEvent(Base):
    """Provider messages already dealt with. Stripe may deliver the same one more than once."""

    __tablename__ = "payment_events"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    type: Mapped[str] = mapped_column(String(100))
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, server_default=func.now())


class Refund(TimestampMixin, Base):
    """Money to give back. A row outlives a crash, so a refund is never forgotten."""

    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    payment_ref: Mapped[str] = mapped_column(String(255), unique=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(default=RefundStatus.QUEUED.value)
    provider_refund_id: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None] = mapped_column(Text)
    # Goes up when the next try must be a new request, and not a repeat of the last one.
    round: Mapped[int] = mapped_column(default=1)
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    order: Mapped[Order] = relationship()


# ---- Messages ----


class Email(Base):
    """Outgoing mail. Written with the change it reports, sent afterwards."""

    __tablename__ = "emails"

    id: Mapped[int] = mapped_column(primary_key=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    recipient: Mapped[str] = mapped_column(String(320))
    reply_to: Mapped[str | None] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(default=EmailStatus.QUEUED.value, index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320))
    message: Mapped[str] = mapped_column(Text)
    preferred_date: Mapped[date | None]
    is_done: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class NewsletterSubscriber(Base):
    __tablename__ = "newsletter_subscribers"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    unsubscribe_token: Mapped[str] = mapped_column(String(64), unique=True)
    # The row stays when someone leaves, so that the link in every old newsletter keeps working.
    is_subscribed: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
