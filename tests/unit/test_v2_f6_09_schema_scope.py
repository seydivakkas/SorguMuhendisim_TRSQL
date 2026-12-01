"""Tests for V2/F6.09 RBAC-scoped SchemaSnapshotV2 projection."""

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
    UniqueConstraintSpec,
    compute_schema_hash_v2,
)
from backend.core.errors import AuthorizationError


def _make_snapshot() -> SchemaSnapshotV2:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="secret_margin", data_type="DECIMAL(10,2)", nullable=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
        unique_constraints=(UniqueConstraintSpec(constraint_name="uq_orders_id", columns=("id",)),),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_orders_customer",
                columns=("customer_id",),
                ref_table="sales.customers",
                ref_columns=("id",),
            ),
            GroupedForeignKey(
                constraint_name="fk_orders_margin_audit",
                columns=("secret_margin",),
                ref_table="hr.margin_audit",
                ref_columns=("margin_code",),
            ),
        ),
    )
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="name", data_type="TEXT", nullable=False),
        ),
    )
    margin_audit = QualifiedTable(
        schema_name="hr",
        table_name="margin_audit",
        qualified_name="hr.margin_audit",
        columns=(
            ColumnInfo(name="margin_code", data_type="TEXT", nullable=False, is_primary_key=True),
            ColumnInfo(name="salary_band", data_type="TEXT", nullable=False),
        ),
    )
    tables = (orders, customers, margin_audit)
    return SchemaSnapshotV2(
        connection_id="conn-sales",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f6_09_01_hides_unauthorized_tables_columns_and_fks() -> None:
    """V2-T-F6.09-01: Denied tables, columns, and FKs targeting forbidden tables vanish."""
    snapshot = _make_snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders", "sales.customers"),
        denied_columns=("sales.orders.secret_margin",),
    )

    scoped = scope_schema_v2(snapshot, auth)
    table_names = [t.qualified_name for t in scoped.tables]
    assert table_names == ["sales.customers", "sales.orders"]

    orders = next(t for t in scoped.tables if t.qualified_name == "sales.orders")
    assert [c.name for c in orders.columns] == ["id", "customer_id", "amount"]
    assert [fk.constraint_name for fk in orders.grouped_foreign_keys] == ["fk_orders_customer"]


def test_v2_t_f6_09_02_policy_change_changes_scope_hash_and_rejects_cross_tenant() -> None:
    """V2-T-F6.09-02: Scope hashes diverge on policy edits and cross-tenant scoping fails."""
    snapshot = _make_snapshot()
    auth_full = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders", "sales.customers"),
        denied_columns=(),
    )
    auth_restricted = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders", "sales.customers"),
        denied_columns=("sales.orders.secret_margin",),
    )

    scoped_full = scope_schema_v2(snapshot, auth_full)
    scoped_restricted = scope_schema_v2(snapshot, auth_restricted)

    assert scoped_full.policy_hash != scoped_restricted.policy_hash
    assert scoped_full.scope_hash != scoped_restricted.scope_hash
    assert scoped_full.schema_hash != scoped_restricted.schema_hash

    wrong_tenant = AuthContext(
        user_id="u-2",
        tenant_id="tenant-other",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    with pytest.raises(AuthorizationError):
        scope_schema_v2(snapshot, wrong_tenant)
