"""Tests for V2/F1.05 cost-weighted schema graph ranking and bridge discovery."""

from __future__ import annotations

from datetime import UTC, datetime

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
from backend.schema_linking import SchemaGraphRanker


def _make_bridge_snapshot() -> SchemaSnapshotV2:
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
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_orders_customer",
                columns=("customer_id",),
                ref_table="sales.customers",
                ref_columns=("id",),
            ),
        ),
    )
    order_items = QualifiedTable(
        schema_name="sales",
        table_name="order_items",
        qualified_name="sales.order_items",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="order_id", data_type="INTEGER", nullable=False),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_items_order",
                columns=("order_id",),
                ref_table="sales.orders",
                ref_columns=("id",),
            ),
        ),
    )
    tables = (customers, orders, order_items)
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f1_05_01_connects_two_terminals_through_bridge_table() -> None:
    """V2-T-F1.05-01: Two terminals connect cleanly via authorized bridge table."""
    snap = _make_bridge_snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.customers", "sales.orders", "sales.order_items"),
    )
    scoped = scope_schema_v2(snap, auth)

    ranked = SchemaGraphRanker().rank(["sales.customers", "sales.order_items"], scoped)
    assert ranked.connected is True
    assert ranked.needs_clarification is False
    assert ranked.bridge_tables == ("sales.orders",)
    assert set(ranked.included_tables) == {"sales.customers", "sales.orders", "sales.order_items"}
    assert len(ranked.edges) == 2


def test_v2_t_f1_05_02_unauthorized_bridge_results_in_disconnected_clarification() -> None:
    """V2-T-F1.05-02: Removing bridge table yields disconnected clarification without leak."""
    snap = _make_bridge_snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.customers", "sales.order_items"),
    )
    scoped = scope_schema_v2(snap, auth)

    ranked = SchemaGraphRanker().rank(["sales.customers", "sales.order_items"], scoped)
    assert ranked.connected is False
    assert ranked.needs_clarification is True
    assert "sales.orders" not in ranked.included_tables
    assert ranked.clarification_reason is not None
