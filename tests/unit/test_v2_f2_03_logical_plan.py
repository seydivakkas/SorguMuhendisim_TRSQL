"""Tests for V2/F2.03 bottom-up typed LogicalPlanV2 inference & v1 QueryPlan adapter."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AggregateExpr,
    AggregateNode,
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    FilterNode,
    FilterPredicate,
    Intent,
    LimitNode,
    QualifiedTable,
    RelationalTree,
    ScanNode,
    SchemaSnapshotV2,
    SortDirection,
    SortNode,
    SortSpec,
    compute_schema_hash_v2,
)
from backend.query_planner import (
    LogicalPlanTypeError,
    compile_typed_logical_plan,
    to_v1_query_plan,
)


def _scoped() -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(orders,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (orders,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f2_03_01_infers_bottom_up_types_grain_and_adapts_v1_query_plan() -> None:
    """V2-T-F2.03-01: Valid tree infers bottom-up types, grain, lineage, and adapts QueryPlan."""
    scoped = _scoped()
    tree = RelationalTree(
        root_id="n_lim",
        nodes=(
            ScanNode(node_id="n_scan", qualified_table="sales.orders", alias="o"),
            FilterNode(
                node_id="n_flt",
                child_id="n_scan",
                predicates=(
                    FilterPredicate(left=ColumnRef(table="o", column="city"), op="=", right_literal="Ankara"),
                ),
            ),
            AggregateNode(
                node_id="n_agg",
                child_id="n_flt",
                group_by=(ColumnRef(table="o", column="city"),),
                aggregates=(
                    AggregateExpr(
                        func="SUM", column=ColumnRef(table="o", column="amount"), alias="total_amount"
                    ),
                ),
            ),
            SortNode(
                node_id="n_srt",
                child_id="n_agg",
                order_by=(SortSpec(column="total_amount", direction=SortDirection.DESC),),
            ),
            LimitNode(node_id="n_lim", child_id="n_srt", limit=5),
        ),
    )

    logical = compile_typed_logical_plan(tree, scoped)  # type: ignore[arg-type]
    assert [c.name for c in logical.output_columns] == ["city", "total_amount"]
    assert logical.output_columns[0].sql_type == "text"
    assert logical.output_columns[1].sql_type == "numeric"
    assert logical.grain == ("o.city",)
    assert logical.lineage_tables == ("sales.orders",)

    v1 = to_v1_query_plan(logical, intent=Intent.RANKING)
    assert v1.tables == ("sales.orders",)
    assert v1.limit == 5
    assert v1.sort is SortDirection.DESC


def test_v2_t_f2_03_02_rejects_type_mismatch_and_missing_column_reference() -> None:
    """V2-T-F2.03-02: String comparison against numeric column or unknown column fails cleanly."""
    scoped = _scoped()

    bad_cmp_tree = RelationalTree(
        root_id="n_flt",
        nodes=(
            ScanNode(node_id="n_scan", qualified_table="sales.orders"),
            FilterNode(
                node_id="n_flt",
                child_id="n_scan",
                predicates=(FilterPredicate(left=ColumnRef(column="amount"), op="=", right_literal="abc"),),
            ),
        ),
    )
    with pytest.raises(LogicalPlanTypeError):
        compile_typed_logical_plan(bad_cmp_tree, scoped)  # type: ignore[arg-type]

    missing_ref_tree = RelationalTree(
        root_id="n_agg",
        nodes=(
            ScanNode(node_id="n_scan", qualified_table="sales.orders"),
            AggregateNode(
                node_id="n_agg",
                child_id="n_scan",
                aggregates=(AggregateExpr(func="SUM", column=ColumnRef(column="secret_salary"), alias="s"),),
            ),
        ),
    )
    with pytest.raises(LogicalPlanTypeError):
        compile_typed_logical_plan(missing_ref_tree, scoped)  # type: ignore[arg-type]
