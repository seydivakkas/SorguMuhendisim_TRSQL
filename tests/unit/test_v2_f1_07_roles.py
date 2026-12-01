"""Tests for V2/F1.07 column SQL role classification."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    Intent,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.schema_linking import classify_column_roles


def test_v2_t_f1_07_01_city_maps_filter_and_tutar_maps_measure() -> None:
    """V2-T-F1.07-01: city receives filter/group roles while amount receives measure."""
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="sehir", data_type="TEXT", nullable=False),
            ColumnInfo(name="tutar", data_type="DECIMAL(12,2)", nullable=False),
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
    scoped = scope_schema_v2(snap, auth)

    result = classify_column_roles("Ankara şehri için toplam tutar nedir?", scoped, intent=Intent.AGGREGATE)
    by_col = {a.column_name: a for a in result.assignments}
    assert by_col["sehir"].primary_role == "filter"
    assert "group" in by_col["sehir"].roles
    assert by_col["tutar"].primary_role == "measure"
    assert result.selected_measure is not None
    assert result.selected_measure.column_name == "tutar"
    assert result.requires_clarification is False


def test_v2_t_f1_07_02_ambiguous_measures_never_selected_blindly() -> None:
    """V2-T-F1.07-02: Equally plausible unspecified measure columns trigger clarification."""
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="gross_amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="net_amount", data_type="DECIMAL(12,2)", nullable=False),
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
    scoped = scope_schema_v2(snap, auth)

    result = classify_column_roles("Toplam sipariş miktarı nedir?", scoped, intent=Intent.AGGREGATE)
    assert result.requires_clarification is True
    assert result.selected_measure is None
    assert set(result.ambiguous_measures) == {"sales.orders.gross_amount", "sales.orders.net_amount"}
