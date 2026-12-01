"""Tests for V2/F3.04 DISTINCT entity counting and 1:N join amplification check."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.sql_validator import validate_aggregation_semantics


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
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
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
    return scope_schema_v2(snap, auth)


def test_v2_t_f3_04_01_distinct_customer_count_passes() -> None:
    """V2-T-F3.04-01: COUNT(DISTINCT c.id) after JOIN passes validation cleanly."""
    scoped = _scoped()
    ev = validate_aggregation_semantics(
        "SELECT COUNT(DISTINCT c.id) FROM sales.customers c JOIN sales.orders o ON o.customer_id = c.id",
        scoped=scoped,  # type: ignore[arg-type]
        distinct_entity_columns=("c.id",),
    )
    assert ev.passed is True
    assert ev.distinct_count_used is True


def test_v2_t_f3_04_02_flags_duplicate_entity_count_after_one_to_many_join() -> None:
    """V2-T-F3.04-02: Non-DISTINCT COUNT after 1:N JOIN fails duplicate-counting check."""
    scoped = _scoped()
    ev = validate_aggregation_semantics(
        "SELECT COUNT(c.id) FROM sales.customers c JOIN sales.orders o ON o.customer_id = c.id",
        scoped=scoped,  # type: ignore[arg-type]
        distinct_entity_columns=("id",),
    )
    assert ev.passed is False
    assert ev.has_join_amplification is True
