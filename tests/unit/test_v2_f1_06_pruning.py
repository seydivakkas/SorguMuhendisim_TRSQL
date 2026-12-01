"""Tests for V2/F1.06 query-aware schema pruning within token budget."""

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
from backend.schema_linking import SchemaBudgetExceededError, prune_schema_for_query


def _make_snapshot() -> SchemaSnapshotV2:
    customers = QualifiedTable(
        schema_name="sales",
        table_name="customers",
        qualified_name="sales.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
            ColumnInfo(name="notes", data_type="TEXT", nullable=True),
        ),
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
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_orders_cust",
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
            ColumnInfo(name="sku", data_type="TEXT", nullable=False),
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
    noise = QualifiedTable(
        schema_name="audit",
        table_name="system_logs",
        qualified_name="audit.system_logs",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="payload", data_type="TEXT", nullable=True),
        ),
    )
    tables = (customers, orders, order_items, noise)
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f1_06_01_preserves_bridge_closure_while_pruning_unrelated_tables() -> None:
    """V2-T-F1.06-01: Irrelevant tables drop cleanly while bridge join path remains intact."""
    snap = _make_snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.customers", "sales.orders", "sales.order_items", "audit.system_logs"),
    )
    scoped = scope_schema_v2(snap, auth)

    # Tight budget sufficient for mandatory closure + highest scored columns, not audit noise
    pruned = prune_schema_for_query(
        scoped=scoped,
        terminals=["sales.customers", "sales.order_items"],
        column_scores={
            ("sales.customers", "city"): 0.95,
            ("sales.orders", "amount"): 0.90,
            ("audit.system_logs", "payload"): 0.01,
        },
        token_budget=55,
    )
    included_names = {entry.qualified_table for entry in pruned.included_tables}
    assert {"sales.customers", "sales.orders", "sales.order_items"} <= included_names
    assert "audit.system_logs" in pruned.pruned_tables
    assert pruned.used_tokens <= 55


def test_v2_t_f1_06_02_mandatory_closure_exceeding_budget_fails_explicitly() -> None:
    """V2-T-F1.06-02: Mandatory terminal/FK closure exceeding budget raises instead of silent drop."""
    snap = _make_snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.customers", "sales.orders", "sales.order_items"),
    )
    scoped = scope_schema_v2(snap, auth)

    with pytest.raises(SchemaBudgetExceededError):
        prune_schema_for_query(
            scoped=scoped,
            terminals=["sales.customers", "sales.order_items"],
            token_budget=10,
        )
