"""Tests for V2/F9.03 dimension hierarchy drill-down/roll-up planning."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    AuthorizationError,
    ColumnInfo,
    ColumnRef,
    ConfigError,
    Dialect,
    FilterNode,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import DrillHierarchyEdge, plan_dimension_drill


def _scoped(*, allow_city: bool = True) -> object:
    cols = [
        ColumnInfo(name="region", data_type="TEXT", nullable=False),
        ColumnInfo(name="net_sales", data_type="DECIMAL(12,2)", nullable=False),
    ]
    if allow_city:
        cols.append(ColumnInfo(name="city", data_type="TEXT", nullable=False))
    sales = QualifiedTable(
        schema_name="sales",
        table_name="regional_sales",
        qualified_name="sales.regional_sales",
        columns=tuple(cols),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(sales,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (sales,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    denied = frozenset() if allow_city else frozenset({"sales.regional_sales.city"})
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales.regional_sales"}),
        denied_columns=denied,
    )
    return scope_schema_v2(snap, auth)


def _edges() -> tuple[DrillHierarchyEdge, ...]:
    return (
        DrillHierarchyEdge(
            parent_level="region",
            parent_column="region",
            child_level="city",
            child_column="city",
            qualified_table="sales.regional_sales",
        ),
    )


def test_v2_t_f9_03_01_region_to_city_drill_down_produces_new_plan() -> None:
    """V2-T-F9.03-01: Drilling region->city compiles a new plan filtered on parent region."""
    scoped = _scoped(allow_city=True)
    req = plan_dimension_drill(
        base_plan_id="plan-reg",
        direction="drill_down",
        from_level="region",
        to_level="city",
        measure_column=ColumnRef(table="sales.regional_sales", column="net_sales"),
        measure_alias="total_sales",
        hierarchy_edges=_edges(),
        scoped=scoped,  # type: ignore[arg-type]
        parent_filter_value="Marmara",
    )
    assert req.requires_reauthorization is True
    assert req.requires_l6_l7_execution is True
    assert req.target_column == "city"
    fnode = req.new_plan.tree.node("filter_parent")
    assert isinstance(fnode, FilterNode)
    assert fnode.predicates[0].right_literal == "Marmara"


def test_v2_t_f9_03_02_unauthorized_child_or_truncated_source_rejected() -> None:
    """V2-T-F9.03-02: Denied child column and truncated source partial roll-up are blocked."""
    scoped_no_city = _scoped(allow_city=False)
    with pytest.raises(AuthorizationError):
        plan_dimension_drill(
            base_plan_id="plan-reg",
            direction="drill_down",
            from_level="region",
            to_level="city",
            measure_column=ColumnRef(table="sales.regional_sales", column="net_sales"),
            measure_alias="total_sales",
            hierarchy_edges=_edges(),
            scoped=scoped_no_city,  # type: ignore[arg-type]
        )

    scoped_ok = _scoped(allow_city=True)
    with pytest.raises(ConfigError):
        plan_dimension_drill(
            base_plan_id="plan-city",
            direction="roll_up",
            from_level="city",
            to_level="region",
            measure_column=ColumnRef(table="sales.regional_sales", column="net_sales"),
            measure_alias="total_sales",
            hierarchy_edges=_edges(),
            scoped=scoped_ok,  # type: ignore[arg-type]
            source_truncated=True,
        )
