"""Tests for V2/F9.04 deterministic KPI cards."""

from __future__ import annotations

from decimal import Decimal

import pytest

from backend.core import ExecutionResult, MetricDefinition
from backend.result_engine import build_kpi_card


def _net_sales_metric() -> MetricDefinition:
    return MetricDefinition(
        metric_id="m_net_sales",
        name="Net Satış",
        expression="SUM(amount - refund)",
        base_table="orders",
        version=2,
    )


def test_v2_t_f9_04_01_net_sales_decimal_accuracy_and_target_variance() -> None:
    """V2-T-F9.04-01: Net sales uses exact Decimal precision with explicit target variance."""
    res = ExecutionResult(
        columns=("net_sales",),
        rows=((Decimal("1250000.75"),),),
    )
    card = build_kpi_card(
        res,
        metric=_net_sales_metric(),
        unit="TRY",
        target_value=Decimal("1000000.00"),
        target_reference="Q2-2026 Budget v1",
    )
    assert isinstance(card.actual_value, Decimal)
    assert card.actual_value == Decimal("1250000.75")
    assert card.formatted_value == "1.250.000,75"
    assert card.metric_version == 2
    assert card.has_target is True
    assert card.target_value == Decimal("1000000.00")
    assert card.target_reference == "Q2-2026 Budget v1"
    assert card.variance_pct == Decimal("25.00")


def test_v2_t_f9_04_02_undefined_target_is_never_fabricated() -> None:
    """V2-T-F9.04-02: Missing target remains None/has_target=False; target without reference fails."""
    res = ExecutionResult(
        columns=("net_sales",),
        rows=((Decimal("420000.50"),),),
    )
    card = build_kpi_card(
        res,
        metric=_net_sales_metric(),
        unit="TRY",
    )
    assert card.has_target is False
    assert card.target_value is None
    assert card.target_reference is None
    assert card.variance_pct is None

    with pytest.raises(ValueError, match="target_reference"):
        build_kpi_card(
            res,
            metric=_net_sales_metric(),
            unit="TRY",
            target_value=Decimal("500000"),
        )
