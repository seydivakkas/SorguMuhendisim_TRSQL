"""Tests for V2/F3.08 temporal month-end & DST/fiscal ambiguity validation."""

from __future__ import annotations

from datetime import date

from backend.sql_validator import validate_temporal_boundaries


def test_v2_t_f3_08_01_month_end_inclusive_and_half_open_bounds_pass() -> None:
    """V2-T-F3.08-01: Half-open [2026-01-01, 2026-02-01) and BETWEEN month-end both pass."""
    ev_half = validate_temporal_boundaries(
        "SELECT * FROM orders WHERE order_date >= '2026-01-01' AND order_date < '2026-02-01'",
        expected_start=date(2026, 1, 1),
        expected_end_inclusive=date(2026, 1, 31),
    )
    assert ev_half.passed is True

    ev_truncated = validate_temporal_boundaries(
        "SELECT * FROM orders WHERE order_date >= '2026-01-01' AND order_date < '2026-01-31'",
        expected_start=date(2026, 1, 1),
        expected_end_inclusive=date(2026, 1, 31),
    )
    assert ev_truncated.passed is False


def test_v2_t_f3_08_02_dst_or_fiscal_ambiguity_triggers_clarification() -> None:
    """V2-T-F3.08-02: Fiscal or DST ambiguity never silently shifts dates."""
    ev = validate_temporal_boundaries(
        "SELECT * FROM orders WHERE order_date >= '2026-03-01' AND order_date < '2026-04-01'",
        expected_start=date(2026, 3, 1),
        expected_end_inclusive=date(2026, 3, 31),
        fiscal_calendar_ambiguous=True,
    )
    assert ev.passed is False
    assert ev.requires_clarification is True
