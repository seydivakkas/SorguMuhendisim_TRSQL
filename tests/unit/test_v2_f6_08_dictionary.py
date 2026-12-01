"""Tests for V2/F6.08 RBAC-scoped live data dictionary builder."""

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
from backend.schema_intelligence import build_data_dictionary


def test_v2_t_f6_08_01_excludes_denied_columns_and_samples_by_default() -> None:
    """V2-T-F6.08-01: Denied columns and raw sample values are absent unless enabled."""
    tbl = QualifiedTable(
        schema_name="hr",
        table_name="employees",
        qualified_name="hr.employees",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="department", data_type="TEXT", nullable=False),
            ColumnInfo(name="salary", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-hr",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (tbl,)),
        captured_at=datetime(2026, 5, 1, 11, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("viewer",),
        allowed_tables=("hr.employees",),
        denied_columns=("hr.employees.salary",),
    )
    scoped = scope_schema_v2(snap, auth)
    notes = (
        ApprovedTermNote(
            target_concept="hr.employees.department",
            canonical_term="Bölüm",
            synonyms=("departman", "birim"),
        ),
    )
    samples = {"hr.employees.department": ("Satış", "Ar-Ge")}

    dictionary = build_data_dictionary(scoped, glossary_notes=notes, sample_lookup=samples)
    assert dictionary.includes_samples is False
    assert [e.column_name for e in dictionary.entries] == ["department", "id"]
    dept = next(e for e in dictionary.entries if e.column_name == "department")
    assert dept.canonical_terms == ("Bölüm",)
    assert dept.synonyms == ("departman", "birim")
    assert dept.sample_values == ()


def test_v2_t_f6_08_02_includes_samples_only_when_explicitly_requested() -> None:
    """V2-T-F6.08-02: Explicit include_samples=True populates samples only for authorized columns."""
    tbl = QualifiedTable(
        schema_name="hr",
        table_name="employees",
        qualified_name="hr.employees",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="department", data_type="TEXT", nullable=False),
            ColumnInfo(name="salary", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-hr",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (tbl,)),
        captured_at=datetime(2026, 5, 1, 11, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("viewer",),
        allowed_tables=("hr.employees",),
        denied_columns=("hr.employees.salary",),
    )
    scoped = scope_schema_v2(snap, auth)
    samples = {
        "hr.employees.department": ("Satış", "Ar-Ge"),
        "hr.employees.salary": ("95000",),
    }

    dictionary = build_data_dictionary(scoped, include_samples=True, sample_lookup=samples)
    assert dictionary.includes_samples is True
    dept = next(e for e in dictionary.entries if e.column_name == "department")
    assert dept.sample_values == ("Satış", "Ar-Ge")
    assert all(e.column_name != "salary" for e in dictionary.entries)
