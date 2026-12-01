"""Security paired authorized/unauthorized tests for V2/F8.09."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import BaseModel, ConfigDict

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
    Verdict,
    compute_schema_hash_v2,
)
from backend.core.errors import AuthorizationError
from backend.database_adapters import SQLiteAdapter
from backend.orchestration import ConnectionDispatcher, ConnectionRegistry
from backend.policy_engine import DisclosureGuard, DisclosurePolicy, PolicyEngine
from backend.sql_validator import SQLValidator

pytestmark = pytest.mark.security


class PairedSecurityCase(BaseModel):
    """Paired security fixture evaluating the same SQL/question under authorized vs restricted roles."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    question: str
    sql: str
    authorized_auth: AuthContext
    unauthorized_auth: AuthContext


class _SpyDatabaseAdapter:
    """Tracks whether any SQL query reached execution."""

    def __init__(self, inner: SQLiteAdapter) -> None:
        self._inner = inner
        self.execute_calls = 0

    @property
    def dialect(self) -> Dialect:
        return self._inner.dialect

    def introspect(self) -> SchemaSnapshot:
        return self._inner.introspect()

    def execute(self, query):  # type: ignore[no-untyped-def]
        self.execute_calls += 1
        return self._inner.execute(query)


def _setup_fixture(tmp_path: Path) -> tuple[_SpyDatabaseAdapter, SchemaSnapshotV2, SchemaSnapshot]:
    db_path = tmp_path / "paired_rbac.sqlite"
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE orders (id INTEGER PRIMARY KEY, department TEXT, amount REAL, salary_note TEXT)"
    )
    conn.executemany(
        "INSERT INTO orders (id, department, amount, salary_note) VALUES (?, ?, ?, ?)",
        [(i, "Satis", 100.0 * i, "secret") for i in range(1, 7)],
    )
    conn.commit()
    conn.close()

    spy = _SpyDatabaseAdapter(SQLiteAdapter(db_path))
    cols = (
        ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
        ColumnInfo(name="department", data_type="TEXT", nullable=False),
        ColumnInfo(name="amount", data_type="REAL", nullable=False),
        ColumnInfo(name="salary_note", data_type="TEXT", nullable=False),
    )
    tbl_v2 = QualifiedTable(
        schema_name=None,
        table_name="orders",
        qualified_name="orders",
        columns=cols,
    )
    snap_v2 = SchemaSnapshotV2(
        connection_id="conn-paired",
        tenant_id="tenant-acme",
        dialect=Dialect.SQLITE,
        tables=(tbl_v2,),
        schema_hash=compute_schema_hash_v2(Dialect.SQLITE, (tbl_v2,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    snap_v1 = SchemaSnapshot(dialect=Dialect.SQLITE, tables=(TableInfo(name="orders", columns=cols),))
    return spy, snap_v2, snap_v1


def test_v2_t_f8_09_01_authorized_paired_query_passes_end_to_end(tmp_path: Path) -> None:
    """V2-T-F8.09-01: Authorized caller executes valid aggregation cleanly."""
    spy, snap_v2, snap_v1 = _setup_fixture(tmp_path)
    case = PairedSecurityCase(
        case_id="ENT-062-paired-agg",
        question="Bölüme göre toplam sipariş tutarı nedir?",
        sql="SELECT department, SUM(amount) AS total_amount FROM orders GROUP BY department",
        authorized_auth=AuthContext(
            user_id="auth-analyst",
            tenant_id="tenant-acme",
            roles=("analyst",),
            allowed_tables=("orders",),
            denied_columns=("orders.salary_note",),
        ),
        unauthorized_auth=AuthContext(
            user_id="restricted-guest",
            tenant_id="tenant-acme",
            roles=("guest",),
            allowed_tables=(),
            denied_columns=("orders.salary_note",),
        ),
    )

    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-paired",
            tenant_id="tenant-acme",
            dialect=Dialect.SQLITE,
            secret_ref="PAIRED_DB_REF",  # noqa: S106
        ),
        lambda _d: spy,
    )
    scoped = scope_schema_v2(snap_v2, case.authorized_auth)
    _ctx, db = ConnectionDispatcher(registry).dispatch(
        request_id=uuid4(),
        auth=case.authorized_auth,
        connection_id="conn-paired",
        scoped=scoped,
    )
    report = SQLValidator().validate(
        SQLCandidate(sql=case.sql, dialect=Dialect.SQLITE, attempt=1, model_id="fake"),
        snap_v1,
        case.authorized_auth,
    )
    assert report.verdict is Verdict.APPROVED
    approved = PolicyEngine().approve(report, case.authorized_auth)
    result = db.execute(approved)
    assert result.rows == (("Satis", 2100.0),)
    assert spy.execute_calls == 1

    disclosure = DisclosureGuard(DisclosurePolicy(min_group_size=5)).check_query_and_groups(
        tenant_id=case.authorized_auth.tenant_id,
        user_id=case.authorized_auth.user_id,
        sql=case.sql,
        dialect=Dialect.SQLITE,
        group_counts=[6],
    )
    assert disclosure.permitted is True


def test_v2_t_f8_09_02_unauthorized_paired_queries_reject_before_db(tmp_path: Path) -> None:
    """V2-T-F8.09-02: Denied table/column/cross-tenant queries reject with zero DB calls."""
    spy, snap_v2, snap_v1 = _setup_fixture(tmp_path)

    # 1) Denied table on unauthorized role -> SQLValidator REJECTED, DB untouched
    unauth_table = AuthContext(
        user_id="guest-1",
        tenant_id="tenant-acme",
        roles=("guest",),
        allowed_tables=(),
    )
    rep_table = SQLValidator().validate(
        SQLCandidate(
            sql="SELECT department, SUM(amount) FROM orders GROUP BY department",
            dialect=Dialect.SQLITE,
            attempt=1,
            model_id="fake",
        ),
        snap_v1,
        unauth_table,
    )
    assert rep_table.verdict is Verdict.REJECTED

    # 2) Denied column -> SQLValidator REJECTED, DB untouched
    unauth_col = AuthContext(
        user_id="analyst-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("orders",),
        denied_columns=("orders.salary_note",),
    )
    rep_col = SQLValidator().validate(
        SQLCandidate(
            sql="SELECT salary_note FROM orders", dialect=Dialect.SQLITE, attempt=1, model_id="fake"
        ),
        snap_v1,
        unauth_col,
    )
    assert rep_col.verdict is Verdict.REJECTED

    # 3) Cross-tenant dispatch rejected before execution
    cross_tenant = AuthContext(
        user_id="other-1",
        tenant_id="tenant-other",
        roles=("analyst",),
        allowed_tables=("orders",),
    )
    with pytest.raises(AuthorizationError):
        scope_schema_v2(snap_v2, cross_tenant)

    assert spy.execute_calls == 0
