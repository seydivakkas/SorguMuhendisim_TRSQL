"""Tests for V2/F3.05 Armstrong FD closure over PK and NOT-NULL unique keys."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    UniqueConstraintSpec,
    compute_schema_hash_v2,
)
from backend.sql_validator import evaluate_group_by_fd


def _scoped() -> object:
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="name", data_type="TEXT", nullable=False),
            ColumnInfo(name="nullable_code", data_type="TEXT", nullable=True),
        ),
        unique_constraints=(
            UniqueConstraintSpec(constraint_name="uq_null_code", columns=("nullable_code",)),
        ),
    )
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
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


def test_v2_t_f3_05_01_pk_functionally_determines_same_table_attributes() -> None:
    """V2-T-F3.05-01: Grouping by PK covers name via intra-table FD closure."""
    scoped = _scoped()
    ev = evaluate_group_by_fd(
        group_by_columns=("sales.customers.id",),
        projected_columns=("sales.customers.id", "sales.customers.name"),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert ev.passed is True
    assert ev.uncovered_projections == ()


def test_v2_t_f3_05_02_rejects_nullable_unique_and_cross_table_assumptions() -> None:
    """V2-T-F3.05-02: Nullable unique keys and unproven cross-table FDs are rejected."""
    scoped = _scoped()

    ev_nullable = evaluate_group_by_fd(
        group_by_columns=("sales.customers.nullable_code",),
        projected_columns=("sales.customers.name",),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert ev_nullable.passed is False

    ev_cross = evaluate_group_by_fd(
        group_by_columns=("sales.orders.customer_id",),
        projected_columns=("sales.customers.name",),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert ev_cross.passed is False
