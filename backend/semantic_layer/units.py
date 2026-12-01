"""Dimensional unit checking and offline dated FX conversion (V2/F4.06)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class UnitDimension(StrEnum):
    CURRENCY = "currency"
    COUNT = "count"
    RATIO = "ratio"
    DURATION = "duration"
    SCALAR = "scalar"


class UnitSpec(Contract):
    """Unit metadata with dimension and optional ISO currency code."""

    unit_code: str = Field(min_length=1)
    dimension: UnitDimension
    currency_code: str | None = None


class MonetaryAmount(Contract):
    """Exact Decimal quantity paired with a ``UnitSpec``."""

    amount: Decimal
    unit: UnitSpec


class OfflineFxRate(Contract):
    """Approved, versioned offline exchange rate valid on a specific date."""

    base_currency: str = Field(min_length=3, max_length=3)
    quote_currency: str = Field(min_length=3, max_length=3)
    rate: Decimal = Field(gt=Decimal("0"))
    effective_date: date
    version: int = Field(default=1, ge=1)
    approved: bool = True


class FxRateTable:
    """Offline store of approved dated FX rates."""

    def __init__(self, rates: Sequence[OfflineFxRate] = ()) -> None:
        self._rates: dict[tuple[str, str, date], OfflineFxRate] = {}
        for r in rates:
            if not r.approved:
                continue
            key = (r.base_currency.upper(), r.quote_currency.upper(), r.effective_date)
            existing = self._rates.get(key)
            if existing is None or r.version > existing.version:
                self._rates[key] = r

    def convert(
        self,
        value: MonetaryAmount,
        target_currency: str,
        *,
        as_of: date,
    ) -> MonetaryAmount:
        """Convert ``value`` into ``target_currency`` using an approved rate for ``as_of``."""
        if value.unit.dimension is not UnitDimension.CURRENCY or not value.unit.currency_code:
            raise ConfigError(
                f"Para birimi dönüşümü yalnızca para birimleri için geçerlidir: {value.unit.unit_code}"
            )
        src = value.unit.currency_code.upper()
        dst = target_currency.upper()
        if src == dst:
            return value
        entry = self._rates.get((src, dst, as_of))
        if entry is None:
            raise ConfigError(
                f"Onaylı kur bulunamadı ({src} -> {dst}, {as_of.isoformat()}); dönüşüm yapılmadan toplanamaz."
            )
        return MonetaryAmount(
            amount=value.amount * entry.rate,
            unit=UnitSpec(unit_code=dst, dimension=UnitDimension.CURRENCY, currency_code=dst),
        )


def add_quantities(
    items: Sequence[MonetaryAmount],
    *,
    target_currency: str | None = None,
    fx_table: FxRateTable | None = None,
    as_of: date | None = None,
) -> MonetaryAmount:
    """Sum quantities only when dimensions/units match or an approved dated FX rate exists."""
    if not items:
        raise ConfigError("Toplama için en az bir miktar gerekir.")

    first = items[0]
    if first.unit.dimension is UnitDimension.CURRENCY:
        dst_currency = (target_currency or first.unit.currency_code or "").upper()
        if not dst_currency:
            raise ConfigError("Para birimi kodu eksik.")
        total = Decimal("0")
        for item in items:
            if item.unit.dimension is not UnitDimension.CURRENCY or not item.unit.currency_code:
                raise ConfigError(
                    f"Farklı boyutlu birimler toplanamaz: "
                    f"{first.unit.dimension.value} vs {item.unit.dimension.value}"
                )
            src_curr = item.unit.currency_code.upper()
            if src_curr == dst_currency:
                total += item.amount
            else:
                if fx_table is None or as_of is None:
                    raise ConfigError(
                        f"Farklı para birimleri ({src_curr} ve {dst_currency}) "
                        "onaylı tarihli kur olmadan toplanamaz."
                    )
                converted = fx_table.convert(item, dst_currency, as_of=as_of)
                total += converted.amount
        return MonetaryAmount(
            amount=total,
            unit=UnitSpec(
                unit_code=dst_currency,
                dimension=UnitDimension.CURRENCY,
                currency_code=dst_currency,
            ),
        )

    total = Decimal("0")
    for item in items:
        if item.unit.dimension != first.unit.dimension or item.unit.unit_code != first.unit.unit_code:
            raise ConfigError(f"Uyumsuz birimler toplanamaz: {first.unit.unit_code} ve {item.unit.unit_code}")
        total += item.amount
    return MonetaryAmount(amount=total, unit=first.unit)


__all__ = [
    "FxRateTable",
    "MonetaryAmount",
    "OfflineFxRate",
    "UnitDimension",
    "UnitSpec",
    "add_quantities",
]
