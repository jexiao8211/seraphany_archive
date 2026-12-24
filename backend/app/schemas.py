"""Request and response bodies. Mirrored by frontend/src/types/index.ts."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from .models import MessageTopic, OrderStatus, PaymentStatus, utcnow
from .places import COUNTRIES, US_STATES

MAX_INT = 2_147_483_647  # what an Integer column can hold
MAX_IMAGES = 10


def text(max_length: int, min_length: int = 1) -> StringConstraints:
    """Trimmed, and without null characters, which PostgreSQL can't store."""
    return StringConstraints(
        strip_whitespace=True, min_length=min_length, max_length=max_length, pattern=r"^[^\x00]*$"
    )


def _known_country(value: str) -> str:
    if value not in COUNTRIES:
        raise ValueError("is not a country code")
    return value


Name = Annotated[str, text(100)]
Password = Annotated[str, Field(min_length=8, max_length=100)]
Country = Annotated[str, AfterValidator(_known_country)]
# Matches the Numeric(10, 2) column, so bad prices are a 422 and not a database error.
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Fee = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str


# ---- Accounts ----


class UserCreate(BaseModel):
    email: EmailStr
    first_name: Name
    last_name: Name
    password: Password


class UserLogin(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(max_length=1000)]


class ProfileUpdate(BaseModel):
    first_name: Name
    last_name: Name


class PasswordChange(BaseModel):
    current_password: Annotated[str, Field(max_length=1000)]
    new_password: Password


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    token: Annotated[str, Field(max_length=200)]
    password: Password


class UserResponse(FromModel):
    id: int
    email: str
    first_name: str
    last_name: str
    is_admin: bool
    created_at: datetime | None


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    limit: int


class AdminStatusUpdate(BaseModel):
    is_admin: bool


# ---- Products ----


def _image_address(value: str) -> str:
    if not value.startswith(("/uploads/", "https://", "http://")):
        raise ValueError("must be an uploaded photo or a web address")
    return value


Images = Annotated[
    list[Annotated[Annotated[str, text(500)], AfterValidator(_image_address)]],
    Field(max_length=MAX_IMAGES),
]
Stock = Annotated[int, Field(ge=0, le=10_000)]


class ProductCreate(BaseModel):
    name: Annotated[str, text(200)]
    description: Annotated[str, text(10_000)]
    price: Price
    category: Name
    images: Images = []
    stock: Stock = 1


class ProductUpdate(BaseModel):
    """Any of a product's fields. Only the ones that are sent change."""

    name: Annotated[str, text(200)] = ""
    description: Annotated[str, text(10_000)] = ""
    price: Price = Decimal(0)
    category: Name = ""
    images: Images = []
    stock: Stock = 0
    is_available: bool = True


class ProductResponse(FromModel):
    id: int
    name: str
    description: str
    price: float
    category: str
    images: Annotated[list[str], BeforeValidator(lambda images: images or [])]  # null in old rows
    stock: int
    is_available: bool
    created_at: datetime | None
    updated_at: datetime | None


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    limit: int


class ImageUploadResponse(BaseModel):
    uploaded_paths: list[str]
    errors: list[str]


# ---- Shipping and tax ----


class ShippingRateInput(BaseModel):
    name: Name
    countries: list[Country] = []  # empty: every country that no other rate names
    price: Fee
    free_over: Price | None = None
    min_days: Annotated[int, Field(ge=0, le=365)] | None = None
    max_days: Annotated[int, Field(ge=0, le=365)] | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _days_in_order(self) -> Self:
        if (
            self.min_days is not None
            and self.max_days is not None
            and self.min_days > self.max_days
        ):
            raise ValueError("The fastest delivery can't take longer than the slowest")
        return self


class ShippingRateResponse(FromModel):
    id: int
    name: str
    countries: list[str]
    price: float
    free_over: float | None
    min_days: int | None
    max_days: int | None
    is_active: bool


class TaxRateInput(BaseModel):
    country: Country
    state: Annotated[str, text(100, min_length=0)] = ""  # empty: the whole country
    percent: Annotated[Decimal, Field(ge=0, le=100, max_digits=6, decimal_places=3)]
    applies_to_shipping: bool = False

    @model_validator(mode="after")
    def _known_us_state(self) -> Self:
        """Addresses hold a code such as NY, so a rate for "New York" would never apply."""
        if self.country == "US" and self.state:
            self.state = self.state.upper()
            if self.state not in US_STATES:
                raise ValueError("Choose a US state")
        return self


class TaxRateResponse(FromModel):
    id: int
    country: str
    state: str
    percent: float
    applies_to_shipping: bool


# ---- Orders ----


class ShippingAddress(BaseModel):
    full_name: Annotated[str, text(100)]
    street: Annotated[str, text(200)]
    street2: Annotated[str, text(200, min_length=0)] = ""
    city: Annotated[str, text(100)]
    state: Annotated[str, text(100, min_length=0)] = ""
    zip_code: Annotated[str, text(20, min_length=0)] = ""
    country: Country
    phone: Annotated[str, text(30, min_length=0)] = ""

    @model_validator(mode="after")
    def _complete_us_address(self) -> Self:
        if self.country == "US":
            self.state = self.state.upper()
            if self.state not in US_STATES:
                raise ValueError("Choose a US state")
            if not self.zip_code:
                raise ValueError("A US address needs a ZIP code")
        return self


class SavedAddress(BaseModel):
    """An address as stored. Orders from the first version have fewer fields and any country text."""

    full_name: str = ""
    street: str = ""
    street2: str = ""
    city: str = ""
    state: str = ""
    zip_code: str = ""
    country: str = ""
    phone: str = ""


class OrderItemCreate(BaseModel):
    product_id: Annotated[int, Field(ge=1, le=MAX_INT)]
    quantity: Annotated[int, Field(ge=1, le=10_000)]


Lines = Annotated[list[OrderItemCreate], Field(min_length=1, max_length=50)]


class QuoteRequest(BaseModel):
    items: Lines
    country: Country | None = None
    state: Annotated[str, text(100, min_length=0)] = ""
    shipping_rate_id: int | None = None


class QuoteLine(BaseModel):
    product_id: int
    name: str | None  # null when the product does not exist
    price: float
    image: str | None
    quantity: int
    available: int  # how many can be bought; less than quantity means the cart must change
    line_total: float


class ShippingOption(BaseModel):
    id: int
    name: str
    price: float
    min_days: int | None
    max_days: int | None


class QuoteResponse(BaseModel):
    lines: list[QuoteLine]
    subtotal: float
    # Empty until a country is given, and when the shop does not deliver there.
    shipping_options: list[ShippingOption]
    shipping_rate_id: int | None  # the option these amounts are for
    shipping_amount: float | None  # null until a country is given
    tax_amount: float | None
    total: float


class OrderCreate(BaseModel):
    items: Lines
    shipping_address: ShippingAddress
    shipping_rate_id: int
    # What the page showed. A different real total is refused.
    expected_total: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=2)]
    checkout_key: UUID


class OrderItemResponse(FromModel):
    id: int
    product_id: int
    quantity: int
    price: float
    product_name: str
    image: str | None


class OrderResponse(FromModel):
    id: int
    user_id: int
    subtotal: float
    shipping_amount: float
    tax_amount: float
    total_amount: float
    status: OrderStatus
    payment_status: PaymentStatus
    shipping_address: SavedAddress | None
    shipping_method: str | None
    items: list[OrderItemResponse]
    can_pay: bool
    can_cancel: bool
    expires_at: datetime | None
    paid_at: datetime | None
    carrier: str | None
    tracking_number: str | None
    tracking_url: str | None
    shipped_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime | None
    updated_at: datetime | None


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    limit: int


class PaymentStart(BaseModel):
    url: str  # where to send the customer to pay


class DemoPayment(BaseModel):
    outcome: Literal["pay", "decline"]


# ---- Admin orders ----


class RefundResponse(FromModel):
    id: int
    amount: float
    status: str
    error: str | None


class AdminOrderResponse(OrderResponse):
    customer_name: str
    customer_email: str
    payment_provider: str | None
    payment_ref: str | None
    refunds: list[RefundResponse]


class AdminOrderListResponse(BaseModel):
    items: list[AdminOrderResponse]
    total: int
    page: int
    limit: int


class ShipOrder(BaseModel):
    carrier: Annotated[str, text(50, min_length=0)] = ""
    tracking_number: Annotated[str, text(100, min_length=0)] = ""


class AdminSummary(BaseModel):
    """What needs doing, for the top of the admin pages."""

    orders_to_ship: int
    refunds_to_fix: int
    new_messages: int


class ShopConfig(BaseModel):
    """What the website needs to know about how this shop is set up."""

    payments: Literal["stripe", "demo", "off"]
    countries: list[str]  # where the shop delivers
    carriers: list[str]


# ---- Messages ----


class ContactCreate(BaseModel):
    topic: MessageTopic = MessageTopic.GENERAL
    name: Name
    email: EmailStr
    message: Annotated[str, text(5000)]
    preferred_date: date | None = None

    @model_validator(mode="after")
    def _date_not_over(self) -> Self:
        # Yesterday in UTC can still be today where the customer is.
        if self.preferred_date and self.preferred_date < utcnow().date() - timedelta(days=1):
            raise ValueError("Choose a date that is not in the past")
        return self


class ContactResponse(FromModel):
    id: int
    topic: MessageTopic
    name: str
    email: str
    message: str
    preferred_date: date | None
    is_done: bool
    created_at: datetime


class ContactListResponse(BaseModel):
    items: list[ContactResponse]
    total: int
    page: int
    limit: int


class ContactUpdate(BaseModel):
    is_done: bool


class NewsletterSignup(BaseModel):
    email: EmailStr


class Unsubscribe(BaseModel):
    token: Annotated[str, text(100, min_length=0)]
