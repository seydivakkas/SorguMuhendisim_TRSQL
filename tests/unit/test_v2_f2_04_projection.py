"""Tests for V2/F2.04 projection planning excluding unrequested and denied columns."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import LogicalPlanTypeError, plan_projections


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


def test_v2_t_f2_04_01_returns_exact_requested_name_and_district() -> None:
    """V2-T-F2.04-01: Projection selects requested name and district only when PK policy is off."""
    scoped = _scoped()
    spec = plan_projections([("crm.customers", "name"), ("crm.customers", "district")], scoped)  # type: ignore[arg-type]
    assert [c.column_name for c in spec.columns] == ["name", "district"]

    with_pk = plan_projections(
        [("crm.customers", "name"), ("crm.customers", "district")],
        scoped,  # type: ignore[arg-type]
        include_pk_policy=True,
    )
    assert [c.column_name for c in with_pk.columns] == ["name", "district", "id"]


def test_v2_t_f2_04_02_rejects_denied_or_fabricated_columns() -> None:
    """V2-T-F2.04-02: Denied PII columns and non-existent fabricated columns fail explicitly."""
    scoped = _scoped()
    with pytest.raises(LogicalPlanTypeError):
        plan_projections([("crm.customers", "tckn")], scoped)  # type: ignore[arg-type]

    with pytest.raises(LogicalPlanTypeError):
        plan_projections([("crm.customers", "fabricated_gold_col")], scoped)  # type: ignore[arg-type]
