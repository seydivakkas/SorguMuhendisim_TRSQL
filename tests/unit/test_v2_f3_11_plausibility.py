"""Tests for V2/F3.11 deterministic result domain, unit, and plausibility checks."""

from __future__ import annotations

from backend.core import ExecutionResult
from backend.result_engine import ColumnDomainRule, check_result_plausibility


def test_v2_t_f3_11_01_allows_negative_net_sales_when_returns_permitted() -> None:
    """V2-T-F3.11-01: Negative net sales with allow_negative=True passes domain check."""
    res = ExecutionResult(
        columns=("city", "net_sales"),
        rows=(("Ankara", 1500.0), ("Izmir", -200.0)),
    )
    check = check_result_plausibility(
        res,
        domain_rules={
            "city": ColumnDomainRule(column_name="city", unit="label"),
            "net_sales": ColumnDomainRule(column_name="net_sales", unit="TRY", allow_negative=True),
        },
    )
    assert check.passed is True
    assert check.violations == ()


def test_v2_t_f3_11_02_flags_invalid_percentage_and_unknown_domain_unit() -> None:
    """V2-T-F3.11-02: Out-of-bounds percentage (>100%) and unknown unit fail plausibility."""
    res = ExecutionResult(
        columns=("return_pct", "mystery_metric"),
        rows=((125.0, 42.0),),
    )
    check = check_result_plausibility(
        res,
        domain_rules={
            "return_pct": ColumnDomainRule(
                column_name="return_pct", unit="percent", allow_negative=False, is_percentage=True
            ),
            "mystery_metric": ColumnDomainRule(column_name="mystery_metric", unit="unknown"),
        },
    )
    assert check.passed is False
    assert len(check.violations) == 2
