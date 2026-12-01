"""Tests for V2/F1.08 cross-lingual Turkish-to-code value mapping."""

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
from backend.rag import ApprovedValueCode, CrossLingualValueMapper


def _scoped() -> tuple[SchemaSnapshotV2, AuthContext]:
    customers = QualifiedTable(
        schema_name="crm",
        table_name="customers",
        qualified_name="crm.customers",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="gender", data_type="CHAR(1)", nullable=False),
            ColumnInfo(name="status", data_type="VARCHAR(8)", nullable=False),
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
    )
    return snap, auth


def test_v2_t_f1_08_01_maps_turkish_kadin_to_code_f() -> None:
    """V2-T-F1.08-01: Turkish 'kadın' resolves accurately to approved code 'F'."""
    snap, auth = _scoped()
    scoped = scope_schema_v2(snap, auth)
    mapper = CrossLingualValueMapper(
        (
            ApprovedValueCode(
                qualified_table="crm.customers",
                column_name="gender",
                canonical_code="F",
                synonyms=("kadın", "kadin", "bayan"),
            ),
            ApprovedValueCode(
                qualified_table="crm.customers",
                column_name="gender",
                canonical_code="M",
                synonyms=("erkek", "bay"),
            ),
        )
    )

    ev = mapper.resolve("kadın", scoped, target_table="crm.customers", target_column="gender")
    assert ev.resolved_code == "F"
    assert ev.ambiguous is False
    assert ev.confidence == 1.0


def test_v2_t_f1_08_02_clarifies_conflicting_codes_and_skips_pii_columns() -> None:
    """V2-T-F1.08-02: Conflicting codes request clarification; PII columns are never mapped."""
    snap, auth = _scoped()
    scoped = scope_schema_v2(snap, auth)
    mapper = CrossLingualValueMapper(
        (
            ApprovedValueCode(
                qualified_table="crm.customers",
                column_name="status",
                canonical_code="PEND",
                synonyms=("bekleyen",),
            ),
            ApprovedValueCode(
                qualified_table="crm.customers",
                column_name="status",
                canonical_code="WAIT_PAY",
                synonyms=("bekleyen",),
            ),
            ApprovedValueCode(
                qualified_table="crm.customers",
                column_name="tckn",
                canonical_code="11111111111",
                synonyms=("ornek_tckn",),
            ),
        )
    )

    amb = mapper.resolve("bekleyen", scoped, target_table="crm.customers", target_column="status")
    assert amb.resolved_code is None
    assert amb.ambiguous is True
    assert set(amb.clarification_candidates) == {"PEND", "WAIT_PAY"}

    pii = mapper.resolve("ornek_tckn", scoped, target_table="crm.customers", target_column="tckn")
    assert pii.resolved_code is None
    assert pii.confidence == 0.0
