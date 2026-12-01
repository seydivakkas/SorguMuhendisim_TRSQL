"""Tests for V2/F9.05 time-series alignment and missing-period preservation."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from backend.core import ExecutionResult
from backend.result_engine import align_time_series


def test_v2_t_f9_05_01_monthly_series_aligned_across_timezones() -> None:
    """V2-T-F9.05-01: Out-of-order UTC timestamps normalize to Istanbul month buckets cleanly."""
    res = ExecutionResult(
        columns=("created_at", "sales"),
        rows=(
            (datetime(2026, 2, 10, 12, 0, tzinfo=UTC), Decimal("200.00")),
            (datetime(2026, 1, 31, 22, 30, tzinfo=UTC), Decimal("150.00")),  # 2026-02-01 in +03:00
            (datetime(2026, 1, 5, 9, 0, tzinfo=UTC), Decimal("100.00")),
        ),
    )
    series = align_time_series(
        res,
        time_column="created_at",
        value_column="sales",
        granularity="month",
        timezone="Europe/Istanbul",
    )
    assert [(p.period_label, p.value, p.is_missing) for p in series.points] == [
        ("2026-01", Decimal("100.00"), False),
        ("2026-02", Decimal("350.00"), False),
    ]
    assert series.missing_count == 0
    assert series.missing_filled_with_zero is False


def test_v2_t_f9_05_02_missing_periods_keep_none_never_zero_filled() -> None:
    """V2-T-F9.05-02: Gap months preserve value=None and is_missing=True instead of zero."""
    res = ExecutionResult(
        columns=("month", "revenue"),
        rows=(
            ("2026-01", Decimal("120")),
            ("2026-03", Decimal("180")),
        ),
    )
    series = align_time_series(res, time_column="month", value_column="revenue", granularity="month")
    assert series.missing_filled_with_zero is False
    assert series.missing_count == 1
    assert [(p.period_label, p.value, p.is_missing) for p in series.points] == [
        ("2026-01", Decimal("120"), False),
        ("2026-02", None, True),
        ("2026-03", Decimal("180"), False),
    ]
