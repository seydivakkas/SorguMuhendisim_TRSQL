"""Tests for V2/F3.01 SQL projection correctness verification."""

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
from backend.sql_validator import verify_projection_correctness


def _scoped() -> object:
    customers = QualifiedTable(
        schema_name="crm",
        table_name="customers",
        qualified_name="crm.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="name", data_type="TEXT", nullable=False),
            ColumnInfo(name="district", data_type="TEXT", nullable=False),
            ColumnInfo(name="tckn", data_type="CHAR(11)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-crm",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(customers,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (customers,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("crm.customers",),
        denied_columns=("crm.customers.tckn",),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f3_01_01_allows_different_output_aliases() -> None:
    """V2-T-F3.01-01: Renamed SELECT aliases pass when underlying columns match expectation."""
    scoped = _scoped()
    ev = verify_projection_correctness(
        "SELECT c.name AS musteri_adi, c.district AS ilce FROM crm.customers AS c",
        expected_columns=("crm.customers.name", "crm.customers.district"),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert ev.passed is True
    assert ev.forbidden_columns == ()


def test_v2_t_f3_01_02_rejects_missing_expected_or_forbidden_output_column() -> None:
    """V2-T-F3.01-02: Missing required column or selecting denied column fails."""
    scoped = _scoped()
    missing_ev = verify_projection_correctness(
        "SELECT c.name FROM crm.customers AS c",
        expected_columns=("crm.customers.name", "crm.customers.district"),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert missing_ev.passed is False
    assert "crm.customers.district" in missing_ev.missing_columns

    forbidden_ev = verify_projection_correctness(
        "SELECT c.name, c.tckn FROM crm.customers AS c",
        expected_columns=("crm.customers.name",),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert forbidden_ev.passed is False
    assert forbidden_ev.forbidden_columns
