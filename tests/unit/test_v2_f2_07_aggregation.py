"""Tests for V2/F2.07 grain-first aggregation & ratio-safe planning."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AggregateExpr,
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import LogicalPlanTypeError, RatioSpec, plan_aggregations


def _scoped() -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="returned_amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="return_ratio", data_type="DECIMAL(5,4)", nullable=False),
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


def test_v2_t_f2_07_01_one_to_many_sales_sum_marks_pre_aggregate_before_join() -> None:
    """V2-T-F2.07-01: 1:N sales aggregation flags pre-aggregation before join & keeps ratio parts."""
    scoped = _scoped()
    spec = plan_aggregations(
        [
            AggregateExpr(
                func="SUM", column=ColumnRef(table="sales.orders", column="amount"), alias="total_sales"
            )
        ],
        grain=("dealer_id",),
        scoped=scoped,  # type: ignore[arg-type]
        ratios=[
            RatioSpec(
                alias="net_return_rate",
                numerator_column=ColumnRef(table="sales.orders", column="returned_amount"),
                denominator_column=ColumnRef(table="sales.orders", column="amount"),
            )
        ],
        has_one_to_many_join=True,
    )
    assert spec.pre_aggregate_before_join is True
    assert spec.ratios[0].numerator_column.column == "returned_amount"
    assert spec.ratios[0].denominator_column.column == "amount"


def test_v2_t_f2_07_02_rejects_averaging_precomputed_ratios() -> None:
    """V2-T-F2.07-02: Directly applying AVG to a known ratio column fails cleanly."""
    scoped = _scoped()
    with pytest.raises(LogicalPlanTypeError):
        plan_aggregations(
            [
                AggregateExpr(
                    func="AVG", column=ColumnRef(table="sales.orders", column="return_ratio"), alias="bad_avg"
                )
            ],
            grain=("dealer_id",),
            scoped=scoped,  # type: ignore[arg-type]
            known_ratio_columns=("return_ratio",),
        )
