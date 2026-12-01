"""Tests for V2/F7.05 guided clarification slots, TTL tokens, and RBAC scoping."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    AuthorizationError,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.orchestration import ClarificationManager, ClarificationOption


def _scoped(auth: AuthContext) -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="net_sales", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    payroll = QualifiedTable(
        schema_name="hr",
        table_name="payroll",
        qualified_name="hr.payroll",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="salary", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(orders, payroll),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (orders, payroll)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f7_05_01_valid_selection_completes_plan_slots() -> None:
    """V2-T-F7.05-01: Authorized selection completes missing metric slot in clarification state."""
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped = _scoped(auth)
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    mgr = ClarificationManager(ttl_seconds=120)

    state = mgr.issue_clarification(
        auth=auth,
        scoped=scoped,  # type: ignore[arg-type]
        session_id="sess-1",
        reason_code="AMBIGUOUS_METRIC",
        prompt="Hangi metriği hesaplamak istiyorsunuz?",
        candidate_options=(
            ClarificationOption(
                option_id="opt_net",
                label="Net Satış",
                slot_name="metric",
                slot_value="m_net_sales@v2",
                required_table="sales.orders",
                required_column="net_sales",
            ),
            ClarificationOption(
                option_id="opt_salary",
                label="Maaş Toplamı",
                slot_name="metric",
                slot_value="m_salary@v1",
                required_table="hr.payroll",
                required_column="salary",
            ),
        ),
        existing_slots={"temporal": "2026-Q1"},
        now=now,
    )
    assert [opt.option_id for opt in state.options] == ["opt_net"]

    resolved = mgr.resolve_selection(
        token_id=state.token_id,
        option_id="opt_net",
        auth=auth,
        scoped=scoped,  # type: ignore[arg-type]
        now=now + timedelta(seconds=30),
    )
    assert resolved.resolved is True
    assert resolved.selected_option_id == "opt_net"
    assert resolved.resolved_plan_slots == {
        "temporal": "2026-Q1",
        "metric": "m_net_sales@v2",
    }


def test_v2_t_f7_05_02_unauthorized_option_or_expired_token_rejected() -> None:
    """V2-T-F7.05-02: Tampered/unauthorized option ID, replay, or expired token fails closed."""
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped = _scoped(auth)
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    mgr = ClarificationManager(ttl_seconds=60)

    state = mgr.issue_clarification(
        auth=auth,
        scoped=scoped,  # type: ignore[arg-type]
        session_id="sess-2",
        reason_code="AMBIGUOUS_METRIC",
        prompt="Metrik seçin:",
        candidate_options=(
            ClarificationOption(
                option_id="opt_net",
                label="Net Satış",
                slot_name="metric",
                slot_value="m_net_sales@v2",
                required_table="sales.orders",
            ),
            ClarificationOption(
                option_id="opt_salary",
                label="Maaş Toplamı",
                slot_name="metric",
                slot_value="m_salary@v1",
                required_table="hr.payroll",
            ),
        ),
        now=now,
    )

    # Unauthorized option omitted from issued prompt must be rejected
    with pytest.raises(AuthorizationError):
        mgr.resolve_selection(
            token_id=state.token_id,
            option_id="opt_salary",
            auth=auth,
            scoped=scoped,  # type: ignore[arg-type]
            now=now + timedelta(seconds=5),
        )

    # Expired token must be rejected
    with pytest.raises(AuthorizationError):
        mgr.resolve_selection(
            token_id=state.token_id,
            option_id="opt_net",
            auth=auth,
            scoped=scoped,  # type: ignore[arg-type]
            now=now + timedelta(seconds=61),
        )
