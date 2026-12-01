"""Tests for V2/F2.06 parameterized filter predicates, 3VL NULL safety, and half-open dates."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import LogicalPlanTypeError, plan_predicates


def _scoped() -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="order_date", data_type="DATE", nullable=False),
            ColumnInfo(name="city", data_type="TEXT", nullable=True),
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


def test_v2_t_f2_06_01_half_open_date_bounds_and_bound_parameters() -> None:
    """V2-T-F2.06-01: Half-open date range becomes (>= start, < end) with typed parameters."""
    scoped = _scoped()
    spec = plan_predicates(
        filters=[("sales.orders", "city", "=", "Ankara"), ("sales.orders", "city", "IS_NOT_NULL", None)],
        temporal_ranges=[("sales.orders", "order_date", date(2026, 1, 1), date(2026, 2, 1))],
        scoped=scoped,  # type: ignore[arg-type]
    )
    ops = [p.op for p in spec.predicates]
    assert ops == ["=", "IS_NOT_NULL", ">=", "<"]
    assert len(spec.parameters) == 3
    assert spec.parameters[1].value == date(2026, 1, 1)
    assert spec.parameters[2].value == date(2026, 2, 1)


def test_v2_t_f2_06_02_rejects_null_equality_and_freeform_expression_objects() -> None:
    """V2-T-F2.06-02: NULL equality comparison and non-literal expression payloads are rejected."""
    scoped = _scoped()
    with pytest.raises(LogicalPlanTypeError):
        plan_predicates(
            filters=[("sales.orders", "city", "=", None)],
            scoped=scoped,  # type: ignore[arg-type]
        )

    with pytest.raises(LogicalPlanTypeError):
        plan_predicates(
            filters=[("sales.orders", "amount", "=", {"raw_sql": "1 OR 1=1"})],
            scoped=scoped,  # type: ignore[arg-type]
        )
