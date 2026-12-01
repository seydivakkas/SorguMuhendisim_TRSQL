"""Tests for V2/F2.09 read-only CTE and correlated subquery planner."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    QualifiedTable,
    RelationalTree,
    ScanNode,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import (
    CtePlanSpec,
    LogicalPlanTypeError,
    SubqueryPredicateSpec,
    compile_typed_logical_plan,
    plan_subqueries_and_ctes,
)


def _scoped() -> tuple[object, RelationalTree]:
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
        ),
    )
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(customers, orders),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (customers, orders)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.customers", "sales.orders"),
    )
    tree = RelationalTree(
        root_id="s1",
        nodes=(ScanNode(node_id="s1", qualified_table="sales.orders"),),
    )
    return scope_schema_v2(snap, auth), tree


def test_v2_t_f2_09_01_exists_and_readonly_cte_with_qualified_scope_succeed() -> None:
    """V2-T-F2.09-01: Read-only non-recursive CTE and scoped EXISTS correlation succeed."""
    scoped, tree = _scoped()
    logical = compile_typed_logical_plan(tree, scoped, plan_id="cte-plan")  # type: ignore[arg-type]

    spec = plan_subqueries_and_ctes(
        ctes=(CtePlanSpec(alias="recent_orders", plan=logical),),
        subqueries=(
            SubqueryPredicateSpec(
                kind="EXISTS",
                outer_tables=("sales.customers",),
                inner_tables=("sales.orders",),
                correlated_outer_refs=(ColumnRef(table="sales.customers", column="id"),),
            ),
        ),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert spec.is_read_only is True
    assert spec.ctes[0].alias == "recent_orders"


def test_v2_t_f2_09_02_rejects_write_cte_and_ambiguous_unqualified_correlation() -> None:
    """V2-T-F2.09-02: Write/recursive CTEs and ambiguous unqualified outer refs fail cleanly."""
    scoped, tree = _scoped()
    logical = compile_typed_logical_plan(tree, scoped, plan_id="cte-plan")  # type: ignore[arg-type]

    with pytest.raises(LogicalPlanTypeError):
        plan_subqueries_and_ctes(
            ctes=(CtePlanSpec(alias="mutated", plan=logical, is_write_dml=True),),
            scoped=scoped,  # type: ignore[arg-type]
        )

    with pytest.raises(LogicalPlanTypeError):
        plan_subqueries_and_ctes(
            subqueries=(
                SubqueryPredicateSpec(
                    kind="EXISTS",
                    outer_tables=("sales.customers", "sales.orders"),
                    inner_tables=("sales.orders",),
                    correlated_outer_refs=(ColumnRef(table=None, column="city"),),
                ),
            ),
            scoped=scoped,  # type: ignore[arg-type]
        )
