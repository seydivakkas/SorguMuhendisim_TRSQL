"""Tests for V2/F6.07 canonical schema diffing."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.core import (
    ColumnInfo,
    Dialect,
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.schema_intelligence import diff_snapshots


def _build_snapshot(tables: tuple[QualifiedTable, ...]) -> SchemaSnapshotV2:
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-a",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
    )


def test_v2_t_f6_07_01_reordering_only_produces_empty_non_breaking_diff() -> None:
    """V2-T-F6.07-01: Permutation of tables and columns yields no diff and breaking=False."""
    tbl_a = QualifiedTable(
        schema_name="erp",
        table_name="invoices",
        qualified_name="erp.invoices",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="total", data_type="DECIMAL(10,2)", nullable=False),
        ),
    )
    tbl_b = QualifiedTable(
        schema_name="erp",
        table_name="customers",
        qualified_name="erp.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="title", data_type="TEXT", nullable=False),
        ),
    )
    tbl_a_reordered = QualifiedTable(
        schema_name="erp",
        table_name="invoices",
        qualified_name="erp.invoices",
        columns=tuple(reversed(tbl_a.columns)),
    )

    snap_1 = _build_snapshot((tbl_a, tbl_b))
    snap_2 = _build_snapshot((tbl_b, tbl_a_reordered))

    diff = diff_snapshots(snap_1, snap_2)
    assert diff.has_changes is False
    assert diff.breaking is False
    assert diff.added_tables == ()
    assert diff.removed_tables == ()
    assert diff.column_changes == ()
    assert diff.constraint_changes == ()
    assert diff.previous_schema_hash == diff.current_schema_hash


def test_v2_t_f6_07_02_detects_breaking_vs_additive_schema_changes() -> None:
    """V2-T-F6.07-02: Removals/type/constraint changes are breaking; pure additions are non-breaking."""
    base_tbl = QualifiedTable(
        schema_name="erp",
        table_name="invoices",
        qualified_name="erp.invoices",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(10,2)", nullable=False),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_inv_cust",
                columns=("customer_id",),
                ref_table="erp.customers",
                ref_columns=("id",),
            ),
        ),
    )
    additive_tbl = QualifiedTable(
        schema_name="erp",
        table_name="invoices",
        qualified_name="erp.invoices",
        columns=(*base_tbl.columns, ColumnInfo(name="notes", data_type="TEXT", nullable=True)),
        grouped_foreign_keys=base_tbl.grouped_foreign_keys,
    )
    breaking_tbl = QualifiedTable(
        schema_name="erp",
        table_name="invoices",
        qualified_name="erp.invoices",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="TEXT", nullable=False),
        ),
        grouped_foreign_keys=(),
    )

    snap_base = _build_snapshot((base_tbl,))
    snap_add = _build_snapshot((additive_tbl,))
    snap_break = _build_snapshot((breaking_tbl,))

    add_diff = diff_snapshots(snap_base, snap_add)
    assert add_diff.has_changes is True
    assert add_diff.breaking is False
    assert [c.change_type for c in add_diff.column_changes] == ["added"]

    break_diff = diff_snapshots(snap_base, snap_break)
    assert break_diff.has_changes is True
    assert break_diff.breaking is True
    change_types = {(c.column_name, c.change_type) for c in break_diff.column_changes}
    assert ("customer_id", "removed") in change_types
    assert ("amount", "type_changed") in change_types
    assert any(c.constraint_name == "fk_inv_cust" and c.breaking for c in break_diff.constraint_changes)
