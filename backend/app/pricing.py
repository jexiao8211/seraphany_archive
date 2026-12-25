"""What an order costs: items, shipping and tax. The website only ever shows what this works out."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ShippingRate, TaxRate
from .places import COUNTRIES
from .schemas import OrderItemCreate, ShippingOption

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


@dataclass
class Charges:
    """The extra costs of delivering somewhere. No rate means the shop doesn't deliver there."""

    options: list[ShippingOption]
    rate: ShippingRate | None
    shipping: Decimal
    tax: Decimal


def merge_lines(lines: Iterable[OrderItemCreate]) -> dict[int, int]:
    """Quantity per product. The same product on two lines must not pass two stock checks."""
    wanted: dict[int, int] = {}
    for line in lines:
        wanted[line.product_id] = wanted.get(line.product_id, 0) + line.quantity
    return wanted


def _active_rates(db: Session) -> Sequence[ShippingRate]:
    return db.scalars(
        select(ShippingRate)
        .where(ShippingRate.is_active)
        .order_by(ShippingRate.price, ShippingRate.id)
    ).all()


def delivery_countries(db: Session) -> list[str]:
    rates = _active_rates(db)
    if any(not rate.countries for rate in rates):
        return sorted(COUNTRIES)
    return sorted({country for rate in rates for country in rate.countries})


def _rate_price(rate: ShippingRate, subtotal: Decimal) -> Decimal:
    return ZERO if rate.free_over is not None and subtotal >= rate.free_over else rate.price


def _tax(db: Session, country: str, state: str, subtotal: Decimal, shipping: Decimal) -> Decimal:
    rates = db.scalars(select(TaxRate).where(TaxRate.country == country)).all()
    by_state = {rate.state.casefold(): rate for rate in rates}
    rate = by_state.get(state.casefold()) or by_state.get("")
    if rate is None:
        return ZERO
    taxed = subtotal + shipping if rate.applies_to_shipping else subtotal
    return (taxed * rate.percent / 100).quantize(CENT, ROUND_HALF_UP)


def charges(
    db: Session, *, country: str, state: str, subtotal: Decimal, rate_id: int | None = None
) -> Charges:
    """Shipping and tax for an address. Picks the cheapest option unless rate_id is one of them."""
    active = _active_rates(db)
    named = [rate for rate in active if country in rate.countries]
    rates = named or [rate for rate in active if not rate.countries]
    rates = sorted(rates, key=lambda rate: _rate_price(rate, subtotal))
    if not rates:
        return Charges([], None, ZERO, ZERO)

    chosen = next((rate for rate in rates if rate.id == rate_id), rates[0])
    shipping = _rate_price(chosen, subtotal)
    options = [
        ShippingOption(
            id=rate.id,
            name=rate.name,
            price=float(_rate_price(rate, subtotal)),
            min_days=rate.min_days,
            max_days=rate.max_days,
        )
        for rate in rates
    ]
    return Charges(options, chosen, shipping, _tax(db, country, state, subtotal, shipping))
