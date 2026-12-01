"""Tests for V2/F9.01 deterministic chart type selection."""

from __future__ import annotations

from datetime import date

from backend.core import ExecutionResult
from backend.result_engine import select_chart_spec


def test_v2_t_f9_01_01_time_series_selects_line_chart() -> None:
    """V2-T-F9.01-01: Temporal dimension + numeric measure selects line chart."""
    res = ExecutionResult(
        columns=("order_month", "net_sales"),
        rows=(
            (date(2026, 1, 1), 120_000.0),
            (date(2026, 2, 1), 135_500.0),
            (date(2026, 3, 1), 142_000.0),
        ),
    )
    selection = select_chart_spec(res)
    assert selection.kind == "line"
    assert selection.series_kind == "time_series"
    assert selection.x == "order_month"
    assert selection.y == "net_sales"
    assert selection.as_core_chart_spec().kind == "line"


def test_v2_t_f9_01_02_high_cardinality_never_selects_pie() -> None:
    """V2-T-F9.01-02: High-cardinality categories never choose pie; above bar cap degrades to table."""
    moderate_rows = tuple((f"City-{i}", 100 + i) for i in range(10))
    moderate = ExecutionResult(columns=("city", "revenue"), rows=moderate_rows)
    sel_mod = select_chart_spec(moderate, prefer_part_to_whole=True, max_pie_categories=6)
    assert sel_mod.kind == "bar"
    assert sel_mod.bounded is True

    huge_rows = tuple((f"SKU-{i}", 50 + i) for i in range(30))
    huge = ExecutionResult(columns=("sku", "revenue"), rows=huge_rows)
    sel_huge = select_chart_spec(
        huge,
        prefer_part_to_whole=True,
        max_pie_categories=6,
        max_bar_categories=20,
    )
    assert sel_huge.kind == "table"
    assert sel_huge.bounded is False

    small_part_to_whole = ExecutionResult(
        columns=("channel", "share"),
        rows=(("Web", 60), ("Mobile", 30), ("Store", 10)),
    )
    sel_pie = select_chart_spec(small_part_to_whole, prefer_part_to_whole=True, max_pie_categories=6)
    assert sel_pie.kind == "pie"
