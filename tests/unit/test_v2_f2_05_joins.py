"""Tests for V2/F2.05 composite-safe join planning blocking Cartesian/unknown fanout."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import LogicalPlanTypeError, plan_joins


def _scoped() -> object:
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),),
    )
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=True),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_orders_cust",
                columns=("customer_id",),
                ref_table="sales.customers",
                ref_columns=("id",),
            ),
        ),
    )
    unrelated = QualifiedTable(
        schema_name="audit",
        table_name="logs",
        qualified_name="audit.logs",
        columns=(ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),),
    )
    tables = (customers, orders, unrelated)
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
        allowed_tables=("sales.customers", "sales.orders", "audit.logs"),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f2_05_01_n_to_1_and_left_join_semantics() -> None:
    """V2-T-F2.05-01: N:1 FK plans cleanly with LEFT join when nullable/optional."""
    scoped = _scoped()
    spec = plan_joins(
        "sales.orders",
        ["sales.customers"],
        scoped,  # type: ignore[arg-type]
        optional_tables=["sales.customers"],
    )
    assert len(spec.joins) == 1
    assert spec.joins[0].cardinality == "N:1"
    assert spec.joins[0].join_type == "LEFT"


def test_v2_t_f2_05_02_rejects_cartesian_and_unsafe_fanout() -> None:
    """V2-T-F2.05-02: Unconnected Cartesian join and unapproved 1:N fanout fail automatically."""
    scoped = _scoped()
    with pytest.raises(LogicalPlanTypeError):
        plan_joins("sales.orders", ["audit.logs"], scoped)  # type: ignore[arg-type]

    with pytest.raises(LogicalPlanTypeError):
        plan_joins("sales.customers", ["sales.orders"], scoped)  # type: ignore[arg-type]
