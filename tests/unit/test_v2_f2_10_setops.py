"""Tests for V2/F2.10 set operations planner (UNION ALL/UNION/INTERSECT/EXCEPT)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    RelationalTree,
    ScanNode,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import (
    LogicalPlanTypeError,
    compile_typed_logical_plan,
    plan_set_operation,
)


def _scoped() -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
        ),
    )
    refunds = QualifiedTable(
        schema_name="sales",
        table_name="refunds",
        qualified_name="sales.refunds",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
            ColumnInfo(name="reason", data_type="TEXT", nullable=False),
        ),
    )
    tables = (orders, refunds)
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders", "sales.refunds"),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f2_10_01_union_all_preserves_duplicates_vs_union() -> None:
    """V2-T-F2.10-01: UNION ALL preserves duplicates; UNION deduplicates matching columns."""
    scoped = _scoped()
    left = compile_typed_logical_plan(
        RelationalTree(
            root_id="s1", nodes=(ScanNode(node_id="s1", qualified_table="sales.orders", columns=("city",)),)
        ),
        scoped,  # type: ignore[arg-type]
        plan_id="left",
    )
    right = compile_typed_logical_plan(
        RelationalTree(
            root_id="s2", nodes=(ScanNode(node_id="s2", qualified_table="sales.refunds", columns=("city",)),)
        ),
        scoped,  # type: ignore[arg-type]
        plan_id="right",
    )

    u_all = plan_set_operation("UNION_ALL", left, right)
    assert u_all.preserves_duplicates is True
    assert [c.name for c in u_all.output_schema] == ["city"]

    u_dist = plan_set_operation("UNION", left, right)
    assert u_dist.preserves_duplicates is False


def test_v2_t_f2_10_02_rejects_mismatched_arity_or_incompatible_types() -> None:
    """V2-T-F2.10-02: Different arity and incompatible types raise LogicalPlanTypeError."""
    scoped = _scoped()
    left = compile_typed_logical_plan(
        RelationalTree(
            root_id="s1", nodes=(ScanNode(node_id="s1", qualified_table="sales.orders", columns=("id",)),)
        ),
        scoped,  # type: ignore[arg-type]
        plan_id="left",
    )
    right_two_cols = compile_typed_logical_plan(
        RelationalTree(
            root_id="s2",
            nodes=(ScanNode(node_id="s2", qualified_table="sales.refunds", columns=("id", "city")),),
        ),
        scoped,  # type: ignore[arg-type]
        plan_id="right_two",
    )
    with pytest.raises(LogicalPlanTypeError):
        plan_set_operation("UNION_ALL", left, right_two_cols)

    right_text = compile_typed_logical_plan(
        RelationalTree(
            root_id="s3", nodes=(ScanNode(node_id="s3", qualified_table="sales.refunds", columns=("city",)),)
        ),
        scoped,  # type: ignore[arg-type]
        plan_id="right_text",
    )
    with pytest.raises(LogicalPlanTypeError):
        plan_set_operation("INTERSECT", left, right_text)
