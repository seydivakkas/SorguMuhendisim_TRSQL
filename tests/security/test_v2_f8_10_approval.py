"""Security tests for V2/F8.10 signed immutable execution approval plans."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.core import (
    ApprovedQuery,
    AuthContext,
    AuthorizationError,
    CheckName,
    CheckResult,
    ColumnInfo,
    Dialect,
    ExecutionResult,
    SchemaSnapshot,
    SecurityViolation,
    Severity,
    SQLCandidate,
    TableInfo,
    ValidationReport,
)
from backend.orchestration import ExecutionApprovalStore, execute_approved_plan

pytestmark = pytest.mark.security


class _StubValidator:
    def validate(
        self,
        candidate: SQLCandidate,
        schema: SchemaSnapshot,
        auth: AuthContext,
    ) -> ValidationReport:
        del schema, auth
        return ValidationReport(
            candidate=candidate,
            checks=(CheckResult(check=CheckName.SYNTAX, passed=True, severity=Severity.INFO),),
        )


class _StubPolicy:
    def approve(self, report: ValidationReport, auth: AuthContext) -> ApprovedQuery:
        return ApprovedQuery(
            sql=report.candidate.sql,
            dialect=report.candidate.dialect,
            report=report,
            max_rows=100,
            timeout_ms=1000,
            auth=auth,
        )


class _SpyExecutor:
    def __init__(self) -> None:
        self.calls: int = 0

    def run(self, query: ApprovedQuery) -> ExecutionResult:
        del query
        self.calls += 1
        return ExecutionResult(columns=("total",), rows=((42,),))


def _auth(roles: tuple[str, ...] = ("analyst",)) -> AuthContext:
    return AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=frozenset(roles),
        allowed_tables=frozenset({"orders"}),
    )


def _schema() -> SchemaSnapshot:
    return SchemaSnapshot(
        dialect=Dialect.POSTGRES,
        tables=(
            TableInfo(
                name="orders",
                columns=(ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),),
            ),
        ),
    )


def test_v2_t_f8_10_01_committed_approved_plan_executes_exact_sql() -> None:
    """V2-T-F8.10-01: Matching committed approval executes through L6->L7 exactly once."""
    store = ExecutionApprovalStore(ttl_seconds=120)
    auth = _auth()
    scope_hash = "a" * 64
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    sql = 'SELECT COUNT(*) AS total FROM "orders"'

    token = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    spy = _SpyExecutor()
    res = execute_approved_plan(
        store=store,
        token_id=token.token_id,
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        schema=_schema(),
        validator=_StubValidator(),
        policy=_StubPolicy(),
        executor=spy,
        expected_sql=sql,
        expected_dialect=Dialect.POSTGRES,
        now=now + timedelta(seconds=10),
    )
    assert spy.calls == 1
    assert res.rows == ((42,),)


def test_v2_t_f8_10_02_and_v2_x_03_tampered_sql_connection_replay_expiry_role_drift_rejected() -> None:
    """V2-T-F8.10-02 & V2-X-03: Tampering, connection switch, replay, expiry, and role change reject."""
    store = ExecutionApprovalStore(ttl_seconds=60)
    auth = _auth(("analyst",))
    scope_hash = "b" * 64
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    sql = 'SELECT COUNT(*) FROM "orders"'
    spy = _SpyExecutor()

    tok_sql = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    with pytest.raises(SecurityViolation):
        execute_approved_plan(
            store=store,
            token_id=tok_sql.token_id,
            auth=auth,
            connection_id="conn-1",
            scope_hash=scope_hash,
            schema=_schema(),
            validator=_StubValidator(),
            policy=_StubPolicy(),
            executor=spy,
            expected_sql='SELECT * FROM "users"',
            now=now + timedelta(seconds=5),
        )

    tok_conn = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    with pytest.raises(SecurityViolation):
        execute_approved_plan(
            store=store,
            token_id=tok_conn.token_id,
            auth=auth,
            connection_id="conn-other",
            scope_hash=scope_hash,
            schema=_schema(),
            validator=_StubValidator(),
            policy=_StubPolicy(),
            executor=spy,
            now=now + timedelta(seconds=5),
        )

    tok_role = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    with pytest.raises(AuthorizationError):
        execute_approved_plan(
            store=store,
            token_id=tok_role.token_id,
            auth=_auth(("viewer",)),
            connection_id="conn-1",
            scope_hash=scope_hash,
            schema=_schema(),
            validator=_StubValidator(),
            policy=_StubPolicy(),
            executor=spy,
            now=now + timedelta(seconds=5),
        )

    tok_exp = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    with pytest.raises(AuthorizationError):
        execute_approved_plan(
            store=store,
            token_id=tok_exp.token_id,
            auth=auth,
            connection_id="conn-1",
            scope_hash=scope_hash,
            schema=_schema(),
            validator=_StubValidator(),
            policy=_StubPolicy(),
            executor=spy,
            now=now + timedelta(seconds=61),
        )

    tok_replay = store.issue_approval(
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        dialect=Dialect.POSTGRES,
        sql=sql,
        now=now,
    )
    execute_approved_plan(
        store=store,
        token_id=tok_replay.token_id,
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        schema=_schema(),
        validator=_StubValidator(),
        policy=_StubPolicy(),
        executor=spy,
        now=now + timedelta(seconds=5),
    )
    with pytest.raises(SecurityViolation):
        execute_approved_plan(
            store=store,
            token_id=tok_replay.token_id,
            auth=auth,
            connection_id="conn-1",
            scope_hash=scope_hash,
            schema=_schema(),
            validator=_StubValidator(),
            policy=_StubPolicy(),
            executor=spy,
            now=now + timedelta(seconds=6),
        )
    assert spy.calls == 1
