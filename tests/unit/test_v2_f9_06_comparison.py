"""Tests for V2/F9.06 period percentage change and zero-denominator handling."""

from __future__ import annotations

from decimal import Decimal

import pytest

from backend.result_engine import compute_period_comparison


def test_v2_t_f9_06_01_hundred_to_one_twenty_yields_twenty_percent() -> None:
    """V2-T-F9.06-01: 100 -> 120 yields +20.00% exactly in Decimal."""
    res = compute_period_comparison(current_value=Decimal("120"), previous_value=Decimal("100"))
    assert res.is_defined is True
    assert res.status == "computed"
    assert res.delta_value == Decimal("20")
    assert res.pct_change == Decimal("20.00")
    assert res.formatted_pct == "+%20,00"


def test_v2_t_f9_06_02_zero_denominator_stays_undefined_or_errors() -> None:
    """V2-T-F9.06-02: Zero previous period returns undefined (None) instead of synthetic percentage."""
    res = compute_period_comparison(current_value=Decimal("50"), previous_value=Decimal("0"))
    assert res.is_defined is False
    assert res.status == "undefined_zero_base"
    assert res.pct_change is None
    assert res.formatted_pct == "Tanımsız"

    with pytest.raises(ZeroDivisionError):
        compute_period_comparison(
            current_value=Decimal("50"),
            previous_value=Decimal("0"),
            zero_base_policy="error",
        )
