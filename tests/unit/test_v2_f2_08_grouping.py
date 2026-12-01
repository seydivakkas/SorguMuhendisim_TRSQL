"""Tests for V2/F2.08 GROUP BY / HAVING separation and FD propagation."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    FilterPredicate,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import HavingPredicate, LogicalPlanTypeError, plan_grouping_and_having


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


def test_v2_t_f2_08_01_group_total_threshold_becomes_having_while_row_filter_stays_where() -> None:
    """V2-T-F2.08-01: Post-aggregate SUM threshold maps to HAVING; row filter stays in WHERE."""
    scoped = _scoped()
    spec = plan_grouping_and_having(
        group_by=[ColumnRef(table="sales.orders", column="id")],
        row_filters=[
            FilterPredicate(
                left=ColumnRef(table="sales.orders", column="city"), op="=", right_literal="Ankara"
            )
        ],
        having_filters=[
            HavingPredicate(
                agg_func="SUM",
                column=ColumnRef(table="sales.orders", column="amount"),
                op=">",
                threshold=1000,
            )
        ],
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert len(spec.where_predicates) == 1
    assert len(spec.having_predicates) == 1
    assert spec.having_predicates[0].agg_func == "SUM"
    assert "sales.orders.city" in spec.fd_dependent_columns


def test_v2_t_f2_08_02_rejects_moving_row_filter_into_having() -> None:
    """V2-T-F2.08-02: Placing a non-aggregate row filter into HAVING fails cleanly."""
    scoped = _scoped()
    with pytest.raises(LogicalPlanTypeError):
        plan_grouping_and_having(
            group_by=[ColumnRef(table="sales.orders", column="city")],
            row_filter_marked_for_having=[
                FilterPredicate(
                    left=ColumnRef(table="sales.orders", column="city"), op="=", right_literal="Ankara"
                )
            ],
            scoped=scoped,  # type: ignore[arg-type]
        )
