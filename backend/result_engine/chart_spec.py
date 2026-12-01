"""Deterministic chart type selection from result schema, cardinality, and temporality (V2/F9.01)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field

from backend.core import ChartSpec, Contract, ExecutionResult
from backend.result_engine.plausibility import ColumnDomainRule, check_result_plausibility

_TEMPORAL_RE = re.compile(r"^\d{4}-\d{2}(?:-\d{2})?(?:[T ]\d{2}:\d{2}(?::\d{2})?)?$")
_TEMPORAL_COL_HINTS = ("date", "day", "week", "month", "quarter", "year", "tarih", "ay", "yil", "donem")


class ChartSelection(Contract):
    """Enriched deterministic chart recommendation convertible to core ``ChartSpec``."""

    kind: Literal["bar", "line", "pie", "table"]
    x: str | None = None
    y: str | None = None
    series_kind: Literal["time_series", "categorical", "part_to_whole", "tabular"]
    cardinality: int = Field(ge=0)
    bounded: bool
    reason: str

    def as_core_chart_spec(self) -> ChartSpec:
        """Return core L8 ``ChartSpec`` summary contract."""
        return ChartSpec(kind=self.kind, x=self.x, y=self.y)


def _is_numeric_value(val: Any) -> bool:
    return isinstance(val, (int, float, Decimal)) and not isinstance(val, bool)


def _is_temporal_column(
    col_name: str,
    values: list[Any],
    explicit_temporal: frozenset[str],
) -> bool:
    lowered = col_name.strip().lower()
    if lowered in explicit_temporal:
        return True
    non_null = [v for v in values if v is not None]
    if non_null and all(isinstance(v, (date, datetime)) for v in non_null):
        return True
    if non_null and all(isinstance(v, str) and bool(_TEMPORAL_RE.fullmatch(v.strip())) for v in non_null):
        return True
    return any(hint in lowered for hint in _TEMPORAL_COL_HINTS) and bool(non_null)


def select_chart_spec(
    result: ExecutionResult,
    *,
    domain_rules: Mapping[str, ColumnDomainRule] | None = None,
    temporal_columns: Iterable[str] = (),
    prefer_part_to_whole: bool = False,
    max_pie_categories: int = 6,
    max_bar_categories: int = 20,
) -> ChartSelection:
    """Choose line/bar/pie/table deterministically with strict cardinality bounds."""
    if domain_rules is not None:
        check = check_result_plausibility(result, domain_rules=domain_rules)
        if not check.passed:
            return ChartSelection(
                kind="table",
                x=None,
                y=None,
                series_kind="tabular",
                cardinality=result.row_count,
                bounded=False,
                reason=f"Sonuç tutarlılık kontrolü geçemediği için tablo gösterimi seçildi: {check.reason}",
            )

    if len(result.columns) < 2 or not result.rows:
        return ChartSelection(
            kind="table",
            x=None,
            y=None,
            series_kind="tabular",
            cardinality=result.row_count,
            bounded=True,
            reason="Grafik için yeterli boyut/ölçü sütunu veya satır bulunmuyor.",
        )

    x_idx, y_idx = 0, 1
    x_col, y_col = result.columns[x_idx], result.columns[y_idx]
    y_vals = [r[y_idx] for r in result.rows if r[y_idx] is not None]
    if not y_vals or not all(_is_numeric_value(v) for v in y_vals):
        return ChartSelection(
            kind="table",
            x=None,
            y=None,
            series_kind="tabular",
            cardinality=result.row_count,
            bounded=False,
            reason="Sayısal ölçü sütunu tespit edilemedi; tablo seçildi.",
        )

    x_vals = [r[x_idx] for r in result.rows]
    distinct_categories = len(dict.fromkeys(x_vals))
    explicit_temporal = frozenset(c.strip().lower() for c in temporal_columns)

    if _is_temporal_column(x_col, x_vals, explicit_temporal):
        return ChartSelection(
            kind="line",
            x=x_col,
            y=y_col,
            series_kind="time_series",
            cardinality=distinct_categories,
            bounded=True,
            reason="Zaman serisi boyutu için çizgi grafik (line) seçildi.",
        )

    all_non_negative = all(v >= 0 for v in y_vals)
    if prefer_part_to_whole and 2 <= distinct_categories <= max_pie_categories and all_non_negative:
        return ChartSelection(
            kind="pie",
            x=x_col,
            y=y_col,
            series_kind="part_to_whole",
            cardinality=distinct_categories,
            bounded=True,
            reason=(
                f"Düşük kardinaliteli ({distinct_categories} kategori) "
                "bütün-parça dağılımı için pasta seçildi."
            ),
        )

    if distinct_categories <= max_bar_categories:
        return ChartSelection(
            kind="bar",
            x=x_col,
            y=y_col,
            series_kind="categorical",
            cardinality=distinct_categories,
            bounded=True,
            reason=(
                f"Kategorik karşılaştırma ({distinct_categories} kategori) "
                "için sınırlandırılmış çubuk grafik seçildi."
            ),
        )

    return ChartSelection(
        kind="table",
        x=None,
        y=None,
        series_kind="tabular",
        cardinality=distinct_categories,
        bounded=False,
        reason=(
            f"Yüksek kardinalite ({distinct_categories} > {max_bar_categories}) "
            "grafik sınırını aştığı için tablo seçildi."
        ),
    )


__all__ = [
    "ChartSelection",
    "select_chart_spec",
]
