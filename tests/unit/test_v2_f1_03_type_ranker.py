"""Tests for V2/F1.03 data-type-aware column ranking."""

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
from backend.schema_linking import (
    evaluate_type_compatibility,
    rank_type_compatible_columns,
)


def _scoped() -> tuple[QualifiedTable, AuthContext]:
    tbl = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="customer_name", data_type="TEXT", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="created_at", data_type="DATE", nullable=False),
            ColumnInfo(name="legacy_blob", data_type="OPAQUE_CUSTOM", nullable=True),
        ),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    return tbl, auth


def test_v2_t_f1_03_01_ortalama_selects_numeric_column_first() -> None:
    """V2-T-F1.03-01: Turkish 'ortalama' routes cleanly to numeric amount column."""
    tbl, auth = _scoped()
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (tbl,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    scoped = scope_schema_v2(snap, auth)

    ranked = rank_type_compatible_columns("Sipariş tutarlarının ortalaması nedir?", scoped)
    assert len(ranked) == 1
    assert ranked[0].column_name == "amount"
    assert ranked[0].compatibility == 1.0
    assert ranked[0].permitted is True


def test_v2_t_f1_03_02_blocks_meaningless_sum_on_text_and_unknown_types() -> None:
    """V2-T-F1.03-02: SUM on TEXT, DATE, or UNKNOWN types is explicitly rejected."""
    tbl, _ = _scoped()
    text_col = tbl.columns[0]
    date_col = tbl.columns[2]
    unk_col = tbl.columns[3]

    c_text = evaluate_type_compatibility(tbl.qualified_name, text_col, operation="sum")
    c_date = evaluate_type_compatibility(tbl.qualified_name, date_col, operation="sum")
    c_unk = evaluate_type_compatibility(tbl.qualified_name, unk_col, operation="sum")

    assert c_text.permitted is False
    assert c_text.compatibility == 0.0
    assert c_date.permitted is False
    assert c_unk.permitted is False
