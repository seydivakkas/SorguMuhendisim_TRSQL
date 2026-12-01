"""Tests for V2/F3.02 SQL JOIN cardinality & double-count fanout validator."""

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
from backend.sql_validator import validate_join_cardinality


def _scoped() -> object:
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="region_code", data_type="TEXT", nullable=False),
        ),
    )
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="region_code", data_type="TEXT", nullable=False),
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


def test_v2_t_f3_02_01_verifies_n_to_1_fk_to_pk_join() -> None:
    """V2-T-F3.02-01: N:1 join on FK -> PK passes with no fanout risk."""
    scoped = _scoped()
    risk = validate_join_cardinality(
        "SELECT o.id, c.region_code FROM sales.orders o JOIN sales.customers c ON o.customer_id = c.id",
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert risk.passed is True
    assert risk.has_fanout_risk is False
    assert risk.cardinality_labels == ("N:1",)


def test_v2_t_f3_02_02_flags_many_to_many_double_count_risk() -> None:
    """V2-T-F3.02-02: Joining two non-unique region_code columns flags N:N double-count risk."""
    scoped = _scoped()
    risk = validate_join_cardinality(
        "SELECT o.id FROM sales.orders o JOIN sales.customers c ON o.region_code = c.region_code",
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert risk.passed is False
    assert risk.has_fanout_risk is True
    assert "N:N" in risk.cardinality_labels
