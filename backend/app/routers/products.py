"""Product listing and admin product management."""

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select

from ..dependencies import DbSession, Limit, Page, RecordId, get_admin_user, get_or_404
from ..models import Product
from ..schemas import ProductCreate, ProductListResponse, ProductResponse, ProductUpdate

router = APIRouter(prefix="/products", tags=["Products"])
admin_only = [Depends(get_admin_user)]


@router.get("", response_model=ProductListResponse)
def list_products(
    db: DbSession,
    page: Page = 1,
    limit: Limit = 100,
    category: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    query = select(Product).where(Product.is_available)
    if category:
        query = query.where(Product.category == category)
    if search:
        query = query.where(Product.name.icontains(search, autoescape=True))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    newest_first = query.order_by(Product.created_at.desc(), Product.id.desc())
    items = db.scalars(newest_first.offset((page - 1) * limit).limit(limit)).all()
    return {"items": items, "total": total, "page": page, "limit": limit}


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: RecordId, db: DbSession) -> Product:
    return get_or_404(db, Product, product_id)


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=admin_only,
)
def create_product(body: ProductCreate, db: DbSession) -> Product:
    product = Product(**body.model_dump())
    db.add(product)
    db.commit()
    return product


@router.put("/{product_id}", response_model=ProductResponse, dependencies=admin_only)
def update_product(product_id: RecordId, body: ProductUpdate, db: DbSession) -> Product:
    product = get_or_404(db, Product, product_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    return product


@router.delete("/{product_id}", response_model=ProductResponse, dependencies=admin_only)
def delete_product(product_id: RecordId, db: DbSession) -> Product:
    """Take a product off sale. The row stays because past orders refer to it."""
    product = get_or_404(db, Product, product_id)
    product.is_available = False
    db.commit()
    return product
