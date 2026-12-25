"""Product listing and admin product management."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select

from ..dependencies import (
    DbSession,
    Limit,
    Page,
    RecordId,
    SearchText,
    fetch_page,
    get_admin_user,
    get_or_404,
)
from ..models import Product
from ..schemas import Fee, ListPage, ProductCreate, ProductResponse, ProductUpdate
from ..storage import is_missing

router = APIRouter(tags=["Products"])
admin = APIRouter(dependencies=[Depends(get_admin_user)])

# The id settles ties, so that no product is on two pages or on none.
SORT_ORDERS = {
    "newest": (Product.created_at.desc(), Product.id.desc()),
    "price_asc": (Product.price, Product.id),
    "price_desc": (Product.price.desc(), Product.id.desc()),
}


class ProductFilters(BaseModel):
    page: Page = 1
    limit: Limit = 24
    category: SearchText = ""
    search: SearchText = ""
    min_price: Fee | None = None
    max_price: Fee | None = None
    in_stock: bool = False
    sort: Literal["newest", "price_asc", "price_desc"] = "newest"


class AdminProductFilters(ProductFilters):
    removed: bool = False


def _list(db: DbSession, filters: ProductFilters, *, is_available: bool) -> dict[str, Any]:
    query = select(Product).where(Product.is_available == is_available)
    if filters.category:
        query = query.where(Product.category == filters.category)
    if filters.search:
        query = query.where(Product.name.icontains(filters.search, autoescape=True))
    if filters.min_price is not None:
        query = query.where(Product.price >= filters.min_price)
    if filters.max_price is not None:
        query = query.where(Product.price <= filters.max_price)
    if filters.in_stock:
        query = query.where(Product.stock > 0)

    return fetch_page(db, query.order_by(*SORT_ORDERS[filters.sort]), filters.page, filters.limit)


@router.get("/products", response_model=ListPage[ProductResponse])
def list_products(db: DbSession, filters: Annotated[ProductFilters, Query()]) -> dict[str, Any]:
    return _list(db, filters, is_available=True)


@admin.get("/admin/products", response_model=ListPage[ProductResponse])
def list_products_for_admin(
    db: DbSession, filters: Annotated[AdminProductFilters, Query()]
) -> dict[str, Any]:
    return _list(db, filters, is_available=not filters.removed)


@router.get("/products/categories")
def list_categories(db: DbSession) -> list[str]:
    """The categories that have something in them."""
    return list(
        db.scalars(
            select(Product.category)
            .where(Product.is_available)
            .distinct()
            .order_by(Product.category)
        )
    )


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: RecordId, db: DbSession) -> Product:
    return get_or_404(db, Product, product_id)


def _check_photos(images: list[str]) -> None:
    """Photos are cleaned up when the form stays open for more than a day."""
    if any(map(is_missing, images)):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A photo is no longer there. Remove it and upload it again."
        )


@admin.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductCreate, db: DbSession) -> Product:
    _check_photos(body.images)
    product = Product(**body.model_dump())
    db.add(product)
    db.commit()
    return product


@admin.put("/products/{product_id}", response_model=ProductResponse)
def update_product(product_id: RecordId, body: ProductUpdate, db: DbSession) -> Product:
    """Change the fields that are sent. Send stock only to change it: sales change it too."""
    product = get_or_404(db, Product, product_id)
    _check_photos([image for image in body.images if image not in (product.images or [])])
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    return product


@admin.delete("/products/{product_id}", response_model=ProductResponse)
def delete_product(product_id: RecordId, db: DbSession) -> Product:
    """Take a product out of the shop. The row stays because past orders refer to it."""
    product = get_or_404(db, Product, product_id)
    product.is_available = False
    db.commit()
    return product


router.include_router(admin)
