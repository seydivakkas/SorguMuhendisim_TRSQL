"""Security tests for V2/F6.10 multi-DB connection dispatching & tenant isolation."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    ConnectionDescriptor,
    Dialect,
    QualifiedTable,
    SchemaSnapshot,
    SchemaSnapshotV2,
    SQLCandidate,
    TableInfo,
    compute_schema_hash_v2,
)
from backend.core.errors import AuthorizationError
from backend.database_adapters import SQLiteAdapter
from backend.orchestration import ConnectionDispatcher, ConnectionRegistry
from backend.policy_engine import PolicyEngine
from backend.sql_validator import SQLValidator

pytestmark = pytest.mark.security


def _setup_sqlite(path: Path, table: str, marker: str) -> SQLiteAdapter:
    conn = sqlite3.connect(path)
    conn.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, label TEXT)")
    conn.execute(f"INSERT INTO {table} (id, label) VALUES (1, ?)", (marker,))
    conn.commit()
    conn.close()
    return SQLiteAdapter(path)


def _make_scoped(tenant_id: str, conn_id: str, table: str) -> tuple[AuthContext, SchemaSnapshotV2]:
    tbl = QualifiedTable(
        schema_name=None,
        table_name=table,
        qualified_name=table,
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="label", data_type="TEXT", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id=conn_id,
        tenant_id=tenant_id,
        dialect=Dialect.SQLITE,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.SQLITE, (tbl,)),
        captured_at=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id=f"user-{tenant_id}",
        tenant_id=tenant_id,
        roles=("analyst",),
        allowed_tables=(table,),
    )
    return auth, snap


def test_v2_t_f6_10_01_parallel_tenant_a_and_b_dispatch_to_exact_dbs(tmp_path: Path) -> None:
    """V2-T-F6.10-01: Tenant A and B dispatch to isolated DB A and DB B with bound hashes."""
    adapter_a = _setup_sqlite(tmp_path / "a.sqlite", "items_a", "TENANT_A_ROW")
    adapter_b = _setup_sqlite(tmp_path / "b.sqlite", "items_b", "TENANT_B_ROW")

    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-a",
            tenant_id="tenant-a",
            dialect=Dialect.SQLITE,
            secret_ref="DB_A_REF",  # noqa: S106
        ),
        lambda _desc: adapter_a,
    )
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-b",
            tenant_id="tenant-b",
            dialect=Dialect.SQLITE,
            secret_ref="DB_B_REF",  # noqa: S106
        ),
        lambda _desc: adapter_b,
    )

    dispatcher = ConnectionDispatcher(registry)
    auth_a, snap_a = _make_scoped("tenant-a", "conn-a", "items_a")
    auth_b, snap_b = _make_scoped("tenant-b", "conn-b", "items_b")
    scoped_a = scope_schema_v2(snap_a, auth_a)
    scoped_b = scope_schema_v2(snap_b, auth_b)

    ctx_a, db_a = dispatcher.dispatch(
        request_id=uuid4(),
        auth=auth_a,
        connection_id="conn-a",
        scoped=scoped_a,
    )
    ctx_b, db_b = dispatcher.dispatch(
        request_id=uuid4(),
        auth=auth_b,
        connection_id="conn-b",
        scoped=scoped_b,
    )

    validator = SQLValidator()
    policy = PolicyEngine()
    snap_v1_a = SchemaSnapshot(
        dialect=Dialect.SQLITE,
        tables=(TableInfo(name="items_a", columns=snap_a.tables[0].columns),),
    )
    snap_v1_b = SchemaSnapshot(
        dialect=Dialect.SQLITE,
        tables=(TableInfo(name="items_b", columns=snap_b.tables[0].columns),),
    )
    rep_a = validator.validate(
        SQLCandidate(
            sql="SELECT label FROM items_a", dialect=ctx_a.dialect, attempt=1, model_id="test-model"
        ),
        snap_v1_a,
        auth_a,
    )
    rep_b = validator.validate(
        SQLCandidate(
            sql="SELECT label FROM items_b", dialect=ctx_b.dialect, attempt=1, model_id="test-model"
        ),
        snap_v1_b,
        auth_b,
    )
    res_a = db_a.execute(policy.approve(rep_a, auth_a))
    res_b = db_b.execute(policy.approve(rep_b, auth_b))
    assert res_a.rows == (("TENANT_A_ROW",),)
    assert res_b.rows == (("TENANT_B_ROW",),)


def test_v2_t_f6_10_02_cross_tenant_connection_or_stale_scope_hash_rejected(tmp_path: Path) -> None:
    """V2-T-F6.10-02: Tenant A token cannot dispatch Tenant B connection or mismatched plan scope."""
    adapter_b = _setup_sqlite(tmp_path / "b.sqlite", "items_b", "TENANT_B_ROW")
    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-b",
            tenant_id="tenant-b",
            dialect=Dialect.SQLITE,
            secret_ref="DB_B_REF",  # noqa: S106
        ),
        lambda _desc: adapter_b,
    )
    dispatcher = ConnectionDispatcher(registry)

    auth_a, snap_a = _make_scoped("tenant-a", "conn-b", "items_b")
    scoped_a = scope_schema_v2(snap_a, auth_a)
    with pytest.raises(AuthorizationError):
        dispatcher.dispatch(
            request_id=uuid4(),
            auth=auth_a,
            connection_id="conn-b",
            scoped=scoped_a,
        )

    auth_b, snap_b = _make_scoped("tenant-b", "conn-b", "items_b")
    scoped_b = scope_schema_v2(snap_b, auth_b)
    with pytest.raises(AuthorizationError):
        dispatcher.dispatch(
            request_id=uuid4(),
            auth=auth_b,
            connection_id="conn-b",
            scoped=scoped_b,
            expected_scope_hash="0" * 64,
        )
