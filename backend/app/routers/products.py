"""Product listing and admin product management."""

from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select

from ..dependencies import DbSession, Limit, Page, RecordId, get_admin_user, get_or_404
from ..models import Product
from ..schemas import ProductCreate, ProductListResponse, ProductResponse, ProductUpdate

router = APIRouter(tags=["Products"])
admin_only = [Depends(get_admin_user)]

Sort = Literal["newest", "price_asc", "price_desc"]
SearchText = Annotated[str | None, Query(max_length=200, pattern=r"^[^\x00]*$")]
PriceLimit = Annotated[Decimal | None, Query(ge=0, max_digits=10, decimal_places=2)]

# The id settles ties, so that no product is on two pages or on none.
SORT_ORDERS = {
    "newest": (Product.created_at.desc(), Product.id.desc()),
    "price_asc": (Product.price, Product.id),
    "price_desc": (Product.price.desc(), Product.id.desc()),
}


def _list(
    db: DbSession,
    page: int,
    limit: int,
    *,
    is_available: bool,
    category: str | None,
    search: str | None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    in_stock: bool = False,
    sort: Sort = "newest",
) -> dict[str, Any]:
    query = select(Product).where(Product.is_available == is_available)
    if category:
        query = query.where(Product.category == category)
    if search and search.strip():
        query = query.where(Product.name.icontains(search.strip(), autoescape=True))
    if min_price is not None:
        query = query.where(Product.price >= min_price)
    if max_price is not None:
        query = query.where(Product.price <= max_price)
    if in_stock:
        query = query.where(Product.stock > 0)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    ordered = query.order_by(*SORT_ORDERS[sort])
    items = db.scalars(ordered.offset((page - 1) * limit).limit(limit)).all()
    return {"items": items, "total": total, "page": page, "limit": limit}


@router.get("/products", response_model=ProductListResponse)
def list_products(
    db: DbSession,
    page: Page = 1,
    limit: Limit = 24,
    category: SearchText = None,
    search: SearchText = None,
    min_price: PriceLimit = None,
    max_price: PriceLimit = None,
    in_stock: bool = False,
    sort: Sort = "newest",
) -> dict[str, Any]:
    return _list(
        db,
        page,
        limit,
        is_available=True,
        category=category,
        search=search,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        sort=sort,
    )


@router.get("/admin/products", response_model=ProductListResponse, dependencies=admin_only)
def list_products_for_admin(
    db: DbSession,
    page: Page = 1,
    limit: Limit = 24,
    category: SearchText = None,
    search: SearchText = None,
    removed: bool = False,
) -> dict[str, Any]:
    return _list(db, page, limit, is_available=not removed, category=category, search=search)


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


@router.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=admin_only,
)
def create_product(body: ProductCreate, db: DbSession) -> Product:
    product = Product(**body.model_dump())
    db.add(product)
    db.commit()
    return product


@router.put("/products/{product_id}", response_model=ProductResponse, dependencies=admin_only)
def update_product(product_id: RecordId, body: ProductUpdate, db: DbSession) -> Product:
    """Change the fields that are sent. Send stock only to change it: sales change it too."""
    product = get_or_404(db, Product, product_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    return product


@router.delete("/products/{product_id}", response_model=ProductResponse, dependencies=admin_only)
def delete_product(product_id: RecordId, db: DbSession) -> Product:
    """Take a product out of the shop. The row stays because past orders refer to it."""
    product = get_or_404(db, Product, product_id)
    product.is_available = False
    db.commit()
    return product
