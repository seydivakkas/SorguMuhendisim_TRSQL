"""Tests for V2/F4.06 — Unit/Currency dimensional checks and offline dated FX."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from backend.core.errors import ConfigError
from backend.semantic_layer import (
    FxRateTable,
    MonetaryAmount,
    OfflineFxRate,
    UnitDimension,
    UnitSpec,
    add_quantities,
)


def test_v2_f4_06_same_unit_sum_and_dated_fx_conversion() -> None:
    """V2-T-F4.06-01: Same-currency sum and approved dated FX conversion work accurately."""
    try_unit = UnitSpec(unit_code="TRY", dimension=UnitDimension.CURRENCY, currency_code="TRY")
    usd_unit = UnitSpec(unit_code="USD", dimension=UnitDimension.CURRENCY, currency_code="USD")

    total_try = add_quantities(
        [
            MonetaryAmount(amount=Decimal("100.25"), unit=try_unit),
            MonetaryAmount(amount=Decimal("49.75"), unit=try_unit),
        ]
    )
    assert total_try.amount == Decimal("150.00")
    assert total_try.unit.currency_code == "TRY"

    fx = FxRateTable(
        [
            OfflineFxRate(
                base_currency="USD",
                quote_currency="TRY",
                rate=Decimal("34.50"),
                effective_date=date(2026, 11, 1),
            )
        ]
    )
    mixed = add_quantities(
        [
            MonetaryAmount(amount=Decimal("100.00"), unit=try_unit),
            MonetaryAmount(amount=Decimal("10.00"), unit=usd_unit),
        ],
        target_currency="TRY",
        fx_table=fx,
        as_of=date(2026, 11, 1),
    )
    assert mixed.amount == Decimal("445.00")


def test_v2_f4_06_mixed_currencies_without_rate_or_mismatched_dimensions_rejected() -> None:
    """V2-T-F4.06-02: Different currencies without approved FX rate cannot be summed."""
    try_unit = UnitSpec(unit_code="TRY", dimension=UnitDimension.CURRENCY, currency_code="TRY")
    usd_unit = UnitSpec(unit_code="USD", dimension=UnitDimension.CURRENCY, currency_code="USD")
    cnt_unit = UnitSpec(unit_code="adet", dimension=UnitDimension.COUNT)

    with pytest.raises(ConfigError, match="onaylı tarihli kur olmadan"):
        add_quantities(
            [
                MonetaryAmount(amount=Decimal("10"), unit=try_unit),
                MonetaryAmount(amount=Decimal("5"), unit=usd_unit),
            ]
        )

    with pytest.raises(ConfigError, match="Farklı boyutlu"):
        add_quantities(
            [
                MonetaryAmount(amount=Decimal("10"), unit=try_unit),
                MonetaryAmount(amount=Decimal("5"), unit=cnt_unit),
            ]
        )
