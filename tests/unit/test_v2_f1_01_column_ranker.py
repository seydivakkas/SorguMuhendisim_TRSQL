"""Tests for V2/F1.01 column-level Turkish semantic linking."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    ApprovedTermNote,
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.schema_linking import ColumnRanker


def _make_snapshot() -> SchemaSnapshotV2:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="created_at", data_type="TIMESTAMP", nullable=False),
            ColumnInfo(name="secret_bonus", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    hr_expenses = QualifiedTable(
        schema_name="hr",
        table_name="expenses",
        qualified_name="hr.expenses",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    payroll = QualifiedTable(
        schema_name="hr",
        table_name="salaries",
        qualified_name="hr.salaries",
        columns=(
            ColumnInfo(name="emp_id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    tables = (orders, hr_expenses, payroll)
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f1_01_01_turkish_satis_tutari_matches_sales_orders_amount() -> None:
    """V2-T-F1.01-01: 'satış tutarı' ranks sales.orders.amount first with domain/type evidence."""
    snap = _make_snapshot()
    auth = AuthContext(
        user_id="analyst-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders", "hr.expenses"),
        denied_columns=("sales.orders.secret_bonus",),
    )
    scoped = scope_schema_v2(snap, auth)
    notes = (
        ApprovedTermNote(
            target_concept="sales.orders.amount",
            canonical_term="Satış Tutarı",
            synonyms=("ciro", "toplam satış"),
        ),
    )

    ranked = ColumnRanker().rank("Geçen ay satış tutarı toplamı nedir?", scoped, glossary_notes=notes)
    assert len(ranked) >= 1
    assert ranked[0].qualified_table == "sales.orders"
    assert ranked[0].column_name == "amount"
    assert ranked[0].type_score == 1.0


def test_v2_t_f1_01_02_excludes_denied_columns_and_out_of_scope_same_named_tables() -> None:
    """V2-T-F1.01-02: Forbidden tables/columns never appear even when sharing column names."""
    snap = _make_snapshot()
    auth = AuthContext(
        user_id="analyst-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
        denied_columns=("sales.orders.secret_bonus",),
    )
    scoped = scope_schema_v2(snap, auth)

    ranked = ColumnRanker().rank("prim secret_bonus ve maaş tutarını getir", scoped, top_k=10)
    names = {(r.qualified_table, r.column_name) for r in ranked}
    assert ("sales.orders", "secret_bonus") not in names
    assert all(r.qualified_table == "sales.orders" for r in ranked)
    assert ("hr.salaries", "amount") not in names
    assert ("hr.expenses", "amount") not in names
