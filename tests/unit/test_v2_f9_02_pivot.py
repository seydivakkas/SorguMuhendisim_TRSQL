"""Tests for V2/F9.02 deterministic Decimal pivot tables and truncation safety."""

from __future__ import annotations

from decimal import Decimal

from backend.core import ExecutionResult
from backend.result_engine import PivotSpec, build_pivot_table


def test_v2_t_f9_02_01_two_by_two_pivot_exact_totals() -> None:
    """V2-T-F9.02-01: 2x2 pivot computes exact row, column, and grand totals in Decimal."""
    res = ExecutionResult(
        columns=("region", "channel", "revenue"),
        rows=(
            ("Marmara", "Online", Decimal("100.50")),
            ("Marmara", "Store", Decimal("50.25")),
            ("Ege", "Online", Decimal("75.00")),
            ("Ege", "Store", Decimal("25.25")),
        ),
        truncated=False,
    )
    pivot = build_pivot_table(
        res,
        spec=PivotSpec(row_dimension="region", col_dimension="channel", value_column="revenue"),
    )
    assert pivot.totals_complete is True
    assert pivot.completeness_label == "complete"
    assert pivot.warning is None
    assert pivot.row_totals == {"Marmara": Decimal("150.75"), "Ege": Decimal("100.25")}
    assert pivot.col_totals == {"Online": Decimal("175.50"), "Store": Decimal("75.50")}
    assert pivot.grand_total == Decimal("251.00")


def test_v2_t_f9_02_02_truncated_result_never_presents_complete_grand_total() -> None:
    """V2-T-F9.02-02: Truncated rows suppress grand_total and flag partial completeness."""
    res = ExecutionResult(
        columns=("region", "channel", "revenue"),
        rows=(("Marmara", "Online", Decimal("100.00")),),
        truncated=True,
    )
    pivot = build_pivot_table(
        res,
        spec=PivotSpec(row_dimension="region", col_dimension="channel", value_column="revenue"),
    )
    assert pivot.totals_complete is False
    assert pivot.completeness_label == "partial_truncated"
    assert pivot.grand_total is None
    assert pivot.partial_grand_total == Decimal("100.00")
    assert pivot.warning is not None
