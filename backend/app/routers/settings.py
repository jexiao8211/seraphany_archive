"""How the shop is set up: what the website may know, and the admin's shipping and tax rates."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import pricing
from ..dependencies import DbSession, RecordId, get_admin_user, get_or_404
from ..models import TRACKING_PAGES, ShippingRate, TaxRate
from ..payments import payment_mode
from ..places import COUNTRIES
from ..schemas import (
    ShippingRateInput,
    ShippingRateResponse,
    ShopConfig,
    TaxRateInput,
    TaxRateResponse,
)

router = APIRouter(tags=["Shop settings"])
admin = APIRouter(prefix="/admin", dependencies=[Depends(get_admin_user)])


@router.get("/config")
def get_shop_config(db: DbSession) -> ShopConfig:
    return ShopConfig(
        payments=payment_mode(),
        countries=pricing.delivery_countries(db),
        carriers=list(TRACKING_PAGES),
    )


@admin.get("/countries")
def list_countries() -> list[str]:
    """Every country code that a rate can be for."""
    return sorted(COUNTRIES)


@admin.get("/shipping-rates", response_model=list[ShippingRateResponse])
def list_shipping_rates(db: DbSession) -> Sequence[ShippingRate]:
    return db.scalars(select(ShippingRate).order_by(ShippingRate.id)).all()


@admin.post(
    "/shipping-rates", response_model=ShippingRateResponse, status_code=status.HTTP_201_CREATED
)
def create_shipping_rate(body: ShippingRateInput, db: DbSession) -> ShippingRate:
    rate = ShippingRate(**body.model_dump())
    db.add(rate)
    db.commit()
    return rate


@admin.put("/shipping-rates/{rate_id}", response_model=ShippingRateResponse)
def update_shipping_rate(rate_id: RecordId, body: ShippingRateInput, db: DbSession) -> ShippingRate:
    rate = get_or_404(db, ShippingRate, rate_id)
    for field, value in body.model_dump().items():
        setattr(rate, field, value)
    db.commit()
    return rate


@admin.delete("/shipping-rates/{rate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shipping_rate(rate_id: RecordId, db: DbSession) -> None:
    """Past orders keep the name and price they were placed with."""
    db.delete(get_or_404(db, ShippingRate, rate_id))
    db.commit()


def _commit_tax_rate(db: DbSession) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "There is already a tax rate for that place"
        ) from None


@admin.get("/tax-rates", response_model=list[TaxRateResponse])
def list_tax_rates(db: DbSession) -> Sequence[TaxRate]:
    return db.scalars(select(TaxRate).order_by(TaxRate.country, TaxRate.state)).all()


@admin.post("/tax-rates", response_model=TaxRateResponse, status_code=status.HTTP_201_CREATED)
def create_tax_rate(body: TaxRateInput, db: DbSession) -> TaxRate:
    rate = TaxRate(**body.model_dump())
    db.add(rate)
    _commit_tax_rate(db)
    return rate


@admin.put("/tax-rates/{rate_id}", response_model=TaxRateResponse)
def update_tax_rate(rate_id: RecordId, body: TaxRateInput, db: DbSession) -> TaxRate:
    rate = get_or_404(db, TaxRate, rate_id)
    for field, value in body.model_dump().items():
        setattr(rate, field, value)
    _commit_tax_rate(db)
    return rate


@admin.delete("/tax-rates/{rate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tax_rate(rate_id: RecordId, db: DbSession) -> None:
    db.delete(get_or_404(db, TaxRate, rate_id))
    db.commit()


router.include_router(admin)
