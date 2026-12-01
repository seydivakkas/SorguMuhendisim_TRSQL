"""Deterministic 2D Decimal pivot table builder with explicit truncation guards (V2/F9.02)."""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import Field

from backend.core import Contract, ExecutionResult

PivotAggKind = Literal["SUM", "COUNT", "AVG"]


class PivotSpec(Contract):
    """Configuration defining row/column dimensions and measure aggregation."""

    row_dimension: str = Field(min_length=1)
    col_dimension: str = Field(min_length=1)
    value_column: str = Field(min_length=1)
    agg: PivotAggKind = "SUM"


class PivotCell(Contract):
    """Single aggregated (row_key, col_key) cell in exact Decimal."""

    row_key: str
    col_key: str
    value: Decimal


class PivotTableResult(Contract):
    """Deterministic pivot table preserving completeness status when rows are truncated."""

    row_keys: tuple[str, ...]
    col_keys: tuple[str, ...]
    cells: tuple[PivotCell, ...]
    row_totals: dict[str, Decimal]
    col_totals: dict[str, Decimal]
    grand_total: Decimal | None
    partial_grand_total: Decimal | None = None
    totals_complete: bool
    completeness_label: Literal["complete", "partial_truncated"]
    warning: str | None = None


def _dec(raw: Any) -> Decimal:
    if isinstance(raw, bool):
        raise ValueError("Pivot ölçüsü boolean olamaz.")
    if isinstance(raw, Decimal):
        return raw
    try:
        return Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"Pivot hücresi Decimal değerine çevrilemedi: {raw!r}") from exc


def _aggregate_bucket(values: list[Decimal], agg: PivotAggKind) -> Decimal:
    if agg == "COUNT":
        return Decimal(len(values))
    total = sum(values, Decimal("0"))
    if agg == "SUM":
        return total
    return (total / Decimal(len(values))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build_pivot_table(result: ExecutionResult, *, spec: PivotSpec) -> PivotTableResult:
    """Group & aggregate an execution result into a deterministic 2D Decimal pivot."""
    cols_lower = [c.lower() for c in result.columns]
    for required in (spec.row_dimension, spec.col_dimension, spec.value_column):
        if required.lower() not in cols_lower:
            raise ValueError(f"Pivot sütunu sonuçlarda bulunamadı: {required}")

    r_idx = cols_lower.index(spec.row_dimension.lower())
    c_idx = cols_lower.index(spec.col_dimension.lower())
    v_idx = cols_lower.index(spec.value_column.lower())

    buckets: dict[tuple[str, str], list[Decimal]] = defaultdict(list)
    row_order: list[str] = []
    col_order: list[str] = []

    for row in result.rows:
        rk = str(row[r_idx]) if row[r_idx] is not None else "(NULL)"
        ck = str(row[c_idx]) if row[c_idx] is not None else "(NULL)"
        if rk not in row_order:
            row_order.append(rk)
        if ck not in col_order:
            col_order.append(ck)
        raw_v = row[v_idx]
        if raw_v is not None:
            buckets[(rk, ck)].append(_dec(raw_v))

    cells: list[PivotCell] = []
    row_totals: dict[str, Decimal] = {rk: Decimal("0") for rk in row_order}
    col_totals: dict[str, Decimal] = {ck: Decimal("0") for ck in col_order}
    running_total = Decimal("0")

    for rk in row_order:
        for ck in col_order:
            vals = buckets.get((rk, ck), [])
            cell_val = _aggregate_bucket(vals, spec.agg) if vals else Decimal("0")
            cells.append(PivotCell(row_key=rk, col_key=ck, value=cell_val))
            row_totals[rk] += cell_val
            col_totals[ck] += cell_val
            running_total += cell_val

    if result.truncated:
        return PivotTableResult(
            row_keys=tuple(row_order),
            col_keys=tuple(col_order),
            cells=tuple(cells),
            row_totals=row_totals,
            col_totals=col_totals,
            grand_total=None,
            partial_grand_total=running_total,
            totals_complete=False,
            completeness_label="partial_truncated",
            warning="Sonuçlar satır sınırı nedeniyle kesildi; kısmi toplamlar tam toplam yerine geçmez.",
        )

    return PivotTableResult(
        row_keys=tuple(row_order),
        col_keys=tuple(col_order),
        cells=tuple(cells),
        row_totals=row_totals,
        col_totals=col_totals,
        grand_total=running_total,
        partial_grand_total=None,
        totals_complete=True,
        completeness_label="complete",
        warning=None,
    )


__all__ = [
    "PivotAggKind",
    "PivotCell",
    "PivotSpec",
    "PivotTableResult",
    "build_pivot_table",
]
