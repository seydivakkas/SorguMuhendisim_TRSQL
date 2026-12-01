"""Grain-first aggregation & ratio-safe SUM/COUNT DISTINCT/AVG planning (V2/F2.07)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core import AggregateExpr, ColumnRef, Contract, ScopedSchemaRef
from backend.query_planner.logical_plan import LogicalPlanTypeError, _is_numeric_like, _map_sql_type


class RatioSpec(Contract):
    """Exact numerator/denominator ratio specification preventing naive AVG-of-ratios."""

    alias: str = Field(min_length=1)
    numerator_column: ColumnRef
    denominator_column: ColumnRef


class AggregateSpec(Contract):
    """Grain-first aggregation plan preserving ratio components and 1:N pre-aggregation."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    grain: tuple[str, ...]
    aggregates: tuple[AggregateExpr, ...]
    ratios: tuple[RatioSpec, ...] = ()
    pre_aggregate_before_join: bool = False


def plan_aggregations(
    aggregates: Sequence[AggregateExpr],
    *,
    grain: Sequence[str],
    scoped: ScopedSchemaRef,
    ratios: Sequence[RatioSpec] = (),
    known_ratio_columns: Sequence[str] = (),
    has_one_to_many_join: bool = False,
) -> AggregateSpec:
    """Plan ``SUM``, ``COUNT``, ``DISTINCT``, ``AVG`` safely; block averaging ratios or double-counting."""
    if not aggregates and not ratios:
        raise LogicalPlanTypeError("Toplulaştırma planı için en az bir ifade veya oran gereklidir.")

    col_types: dict[tuple[str, str], str] = {}
    col_only: dict[str, list[str]] = {}
    for tbl in scoped.tables:
        for col in tbl.columns:
            st = _map_sql_type(col.data_type)
            col_types[(tbl.qualified_name.lower(), col.name.lower())] = st
            col_types[(tbl.table_name.lower(), col.name.lower())] = st
            col_only.setdefault(col.name.lower(), []).append(st)

    ratio_cols = {c.strip().lower() for c in known_ratio_columns if c.strip()}

    def resolve_type(ref: ColumnRef) -> str:
        ck = ref.column.lower()
        if ref.table:
            tk = ref.table.lower()
            found = col_types.get((tk, ck))
            if found is None:
                raise LogicalPlanTypeError(f"Toplulaştırma sütunu kapsamda yok: {ref.table}.{ref.column}")
            return found
        candidates = col_only.get(ck, [])
        if not candidates:
            raise LogicalPlanTypeError(f"Toplulaştırma sütunu kapsamda yok: {ref.column}")
        return candidates[0]

    for agg in aggregates:
        if agg.column is not None:
            dt = resolve_type(agg.column)
            if agg.func in {"SUM", "AVG"} and not _is_numeric_like(dt):  # type: ignore[arg-type]
                raise LogicalPlanTypeError(
                    f"{agg.func} yalnızca sayısal alanlarda kullanılabilir: {agg.column.column}"
                )
            if agg.func == "AVG" and agg.column.column.lower() in ratio_cols:
                raise LogicalPlanTypeError(
                    f"Oran sütunu ({agg.column.column}) üzerinde doğrudan ortalama (AVG) "
                    "alınamaz; pay/payda kullanın."
                )

    for ratio in ratios:
        num_t = resolve_type(ratio.numerator_column)
        den_t = resolve_type(ratio.denominator_column)
        if not _is_numeric_like(num_t) or not _is_numeric_like(den_t):  # type: ignore[arg-type]
            raise LogicalPlanTypeError("Oran pay ve payda sütunları sayısal olmalıdır.")

    return AggregateSpec(
        scope_hash=scoped.scope_hash,
        grain=tuple(grain),
        aggregates=tuple(aggregates),
        ratios=tuple(ratios),
        pre_aggregate_before_join=has_one_to_many_join,
    )


__all__ = [
    "AggregateSpec",
    "RatioSpec",
    "plan_aggregations",
]
