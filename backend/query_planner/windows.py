"""Window function planner enforcing explicit partition/order/frame & dialect caps (V2/F2.11)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import ColumnRef, Contract, Dialect, ScopedSchemaRef, SortSpec
from backend.query_planner.logical_plan import LogicalPlanTypeError

WindowFuncKind = Literal["ROW_NUMBER", "RANK", "DENSE_RANK", "SUM", "AVG", "COUNT"]

_DIALECT_WINDOW_SUPPORT: dict[Dialect, frozenset[str]] = {
    Dialect.POSTGRES: frozenset({"ROWS", "RANGE", "GROUPS"}),
    Dialect.SQLITE: frozenset({"ROWS", "RANGE"}),
}


class WindowFrameSpec(Contract):
    """Explicit window frame clause preventing implicit cumulative surprises."""

    unit: Literal["ROWS", "RANGE", "GROUPS"]
    start_bound: str = Field(min_length=1)
    end_bound: str = Field(min_length=1)


class WindowSpec(Contract):
    """Typed analytical window specification with tie and clarification flags."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    func: WindowFuncKind
    alias: str = Field(min_length=1)
    target_column: ColumnRef | None = None
    partition_by: tuple[ColumnRef, ...] = ()
    order_by: tuple[SortSpec, ...] = ()
    frame: WindowFrameSpec | None = None
    preserves_ties: bool = False
    requires_clarification: bool = False
    clarification_reason: str | None = None


def plan_window_function(
    *,
    func: WindowFuncKind,
    alias: str,
    scoped: ScopedSchemaRef,
    target_column: ColumnRef | None = None,
    partition_by: Sequence[ColumnRef] = (),
    order_by: Sequence[SortSpec] = (),
    frame: WindowFrameSpec | None = None,
    dialect: Dialect = Dialect.POSTGRES,
) -> WindowSpec:
    """Plan a typed window specification; abstain if running frame/dialect is ambiguous/unsupported."""
    valid_cols: set[tuple[str, str]] = set()
    all_names: set[str] = set()
    for tbl in scoped.tables:
        for col in tbl.columns:
            valid_cols.add((tbl.qualified_name.lower(), col.name.lower()))
            valid_cols.add((tbl.table_name.lower(), col.name.lower()))
            all_names.add(col.name.lower())

    for ref in (*partition_by, *((target_column,) if target_column else ())):
        ck = ref.column.lower()
        if ref.table:
            if (ref.table.lower(), ck) not in valid_cols:
                raise LogicalPlanTypeError(f"Pencere sütunu kapsamda yok: {ref.table}.{ref.column}")
        elif ck not in all_names:
            raise LogicalPlanTypeError(f"Pencere sütunu kapsamda yok: {ref.column}")

    if func in {"RANK", "DENSE_RANK", "ROW_NUMBER"} and not order_by:
        return WindowSpec(
            scope_hash=scoped.scope_hash,
            func=func,
            alias=alias,
            target_column=target_column,
            partition_by=tuple(partition_by),
            order_by=(),
            frame=frame,
            preserves_ties=func in {"RANK", "DENSE_RANK"},
            requires_clarification=True,
            clarification_reason=f"{func} penceresi için sıralama ölçütü (ORDER BY) belirtilmelidir.",
        )

    if func in {"SUM", "AVG", "COUNT"} and order_by and frame is None:
        return WindowSpec(
            scope_hash=scoped.scope_hash,
            func=func,
            alias=alias,
            target_column=target_column,
            partition_by=tuple(partition_by),
            order_by=tuple(order_by),
            frame=None,
            preserves_ties=False,
            requires_clarification=True,
            clarification_reason=(
                "Sıralı pencere toplamında çerçeve (ROWS/RANGE frame) açıkça belirtilmedi; "
                "belirsizlik nedeniyle netleştirme gerekiyor."
            ),
        )

    if frame is not None:
        supported = _DIALECT_WINDOW_SUPPORT.get(dialect, frozenset())
        if frame.unit not in supported:
            return WindowSpec(
                scope_hash=scoped.scope_hash,
                func=func,
                alias=alias,
                target_column=target_column,
                partition_by=tuple(partition_by),
                order_by=tuple(order_by),
                frame=frame,
                preserves_ties=False,
                requires_clarification=True,
                clarification_reason=(
                    f"{dialect.value} diyalekti '{frame.unit}' pencere çerçevesini desteklemiyor."
                ),
            )

    return WindowSpec(
        scope_hash=scoped.scope_hash,
        func=func,
        alias=alias,
        target_column=target_column,
        partition_by=tuple(partition_by),
        order_by=tuple(order_by),
        frame=frame,
        preserves_ties=func in {"RANK", "DENSE_RANK"},
        requires_clarification=False,
    )


__all__ = [
    "WindowFrameSpec",
    "WindowFuncKind",
    "WindowSpec",
    "plan_window_function",
]
