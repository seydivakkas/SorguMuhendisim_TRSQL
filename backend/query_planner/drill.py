"""Dimension hierarchy drill-down / roll-up planner generating new L6/L7 queries (V2/F9.03)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import (
    AggregateExpr,
    AggregateNode,
    AuthorizationError,
    ColumnRef,
    Contract,
    FilterNode,
    FilterPredicate,
    RelationalTree,
    RelNode,
    ScanNode,
    ScopedSchemaRef,
)
from backend.core.errors import ConfigError
from backend.query_planner.logical_plan import LogicalPlanV2, compile_typed_logical_plan

DrillDirection = Literal["drill_down", "roll_up"]


class DrillHierarchyEdge(Contract):
    """Directed edge from a coarser parent level (e.g. ``region``) to child level (e.g. ``city``)."""

    parent_level: str = Field(min_length=1)
    parent_column: str = Field(min_length=1)
    child_level: str = Field(min_length=1)
    child_column: str = Field(min_length=1)
    qualified_table: str = Field(min_length=1)


class DrillRequest(Contract):
    """Authorized drill-down or roll-up query specification backed by a fresh ``LogicalPlanV2``."""

    base_plan_id: str = Field(min_length=1)
    direction: DrillDirection
    from_level: str = Field(min_length=1)
    to_level: str = Field(min_length=1)
    dimension_table: str = Field(min_length=1)
    target_column: str = Field(min_length=1)
    parent_filter_value: str | None = None
    new_plan: LogicalPlanV2
    requires_reauthorization: Literal[True] = True
    requires_l6_l7_execution: Literal[True] = True


def plan_dimension_drill(
    *,
    base_plan_id: str,
    direction: DrillDirection,
    from_level: str,
    to_level: str,
    measure_column: ColumnRef,
    measure_alias: str,
    hierarchy_edges: Sequence[DrillHierarchyEdge],
    scoped: ScopedSchemaRef,
    parent_filter_value: str | None = None,
    source_truncated: bool = False,
) -> DrillRequest:
    """Compile a fresh authorized query plan along a verified hierarchy edge (never partial roll-up)."""
    if source_truncated:
        raise ConfigError(
            "Kısmi/kesilmiş (truncated) sonuçlar üzerinde yerel toplam/roll-up yapılamaz; "
            "tam taban sorgusu gereklidir."
        )

    matched_edge: DrillHierarchyEdge | None = None
    from_l = from_level.strip().lower()
    to_l = to_level.strip().lower()

    for edge in hierarchy_edges:
        if direction == "drill_down":
            if edge.parent_level.lower() == from_l and edge.child_level.lower() == to_l:
                matched_edge = edge
                break
        elif edge.child_level.lower() == from_l and edge.parent_level.lower() == to_l:
            matched_edge = edge
            break

    if matched_edge is None:
        raise ValueError(f"Geçersiz hiyerarşi geçişi ({direction}): {from_level} -> {to_level}")

    target_col = matched_edge.child_column if direction == "drill_down" else matched_edge.parent_column
    req_tbl = matched_edge.qualified_table.strip().lower()
    table_obj = next(
        (
            t
            for t in scoped.tables
            if t.qualified_name.lower() == req_tbl or t.table_name.lower() == req_tbl.rsplit(".", 1)[-1]
        ),
        None,
    )
    if table_obj is None:
        raise AuthorizationError("Hedef boyut tablosu aktif kullanıcı yetki kapsamında değil.")
    if not any(c.name.lower() == target_col.lower() for c in table_obj.columns):
        raise AuthorizationError("Hedef alt boyut sütunu aktif kullanıcı yetki kapsamında değil.")

    nodes: list[RelNode] = [
        ScanNode(node_id="scan_dim", qualified_table=table_obj.qualified_name),
    ]
    agg_child_id = "scan_dim"

    if direction == "drill_down" and parent_filter_value is not None:
        nodes.append(
            FilterNode(
                node_id="filter_parent",
                child_id="scan_dim",
                predicates=(
                    FilterPredicate(
                        left=ColumnRef(table=table_obj.qualified_name, column=matched_edge.parent_column),
                        op="=",
                        right_literal=parent_filter_value,
                    ),
                ),
            )
        )
        agg_child_id = "filter_parent"

    nodes.append(
        AggregateNode(
            node_id="agg_drill",
            child_id=agg_child_id,
            group_by=(ColumnRef(table=table_obj.qualified_name, column=target_col),),
            aggregates=(AggregateExpr(func="SUM", column=measure_column, alias=measure_alias),),
        )
    )

    new_tree = RelationalTree(root_id="agg_drill", nodes=tuple(nodes))
    compiled_plan = compile_typed_logical_plan(
        plan_id=f"{base_plan_id}-{direction}-{to_level}",
        tree=new_tree,
        scoped=scoped,
    )

    return DrillRequest(
        base_plan_id=base_plan_id,
        direction=direction,
        from_level=from_level,
        to_level=to_level,
        dimension_table=table_obj.qualified_name,
        target_column=target_col,
        parent_filter_value=parent_filter_value,
        new_plan=compiled_plan,
        requires_reauthorization=True,
        requires_l6_l7_execution=True,
    )


__all__ = [
    "DrillDirection",
    "DrillHierarchyEdge",
    "DrillRequest",
    "plan_dimension_drill",
]
