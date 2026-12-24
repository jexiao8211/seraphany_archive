"""Request and response bodies."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

from .models import OrderStatus

MAX_INT = 2_147_483_647  # what an Integer column can hold

NonEmpty = Annotated[str, Field(min_length=1)]
Name = Annotated[str, Field(min_length=1, max_length=100)]
# Matches the Numeric(10, 2) column, so bad prices are a 422 and not a database error.
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Users ----


class UserCreate(BaseModel):
    email: EmailStr
    first_name: Name
    last_name: Name
    password: str = Field(min_length=8, max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(FromModel):
    id: int
    email: str
    first_name: str
    last_name: str
    is_admin: bool
    created_at: datetime | None
    updated_at: datetime | None


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    limit: int


class AdminStatusUpdate(BaseModel):
    is_admin: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenRefresh(BaseModel):
    refresh_token: str


# ---- Products ----


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: NonEmpty
    price: Price
    category: Name
    images: list[str] = []


class ProductUpdate(ProductCreate):
    """Any of a product's fields. Only the ones that are sent change."""

    name: str = Field(default="", min_length=1, max_length=200)
    description: NonEmpty = ""
    price: Price = Decimal(0)
    category: Name = ""


class ProductResponse(FromModel):
    id: int
    name: str
    description: str
    price: float
    category: str
    images: Annotated[list[str], BeforeValidator(lambda images: images or [])]  # null in old rows
    is_available: bool
    created_at: datetime | None
    updated_at: datetime | None


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    limit: int


# ---- Orders ----


class ShippingAddress(BaseModel):
    street: NonEmpty
    city: NonEmpty
    state: NonEmpty
    zip_code: NonEmpty
    country: NonEmpty


class OrderItemCreate(BaseModel):
    product_id: int = Field(ge=1, le=MAX_INT)
    quantity: int = Field(ge=1, le=MAX_INT)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1)
    shipping_address: ShippingAddress


class OrderItemResponse(FromModel):
    id: int
    product_id: int
    quantity: int
    price: float
    product_name: str


class OrderResponse(FromModel):
    id: int
    user_id: int
    total_amount: float
    status: OrderStatus
    shipping_address: ShippingAddress | None
    items: list[OrderItemResponse]
    created_at: datetime | None
    updated_at: datetime | None


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderStatusResponse(BaseModel):
    message: str
    order_id: int
    new_status: OrderStatus


class OrderCancelResponse(BaseModel):
    message: str
    order_id: int
    status: OrderStatus


# ---- Other ----


class ImageUploadResponse(BaseModel):
    uploaded_paths: list[str]
    errors: list[str]
    message: str


class MessageResponse(BaseModel):
    message: str
