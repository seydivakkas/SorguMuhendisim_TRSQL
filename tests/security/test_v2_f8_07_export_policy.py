"""Security tests for V2/F8.07 live-reauthorized CSV/JSON export policy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.core import AuthContext
from backend.core.errors import AuthorizationError
from backend.observability import InMemoryAuditSink
from backend.policy_engine import ExportPolicyEnforcer, ExportRequest

pytestmark = pytest.mark.security


def test_v2_t_f8_07_01_authorized_csv_export_succeeds_with_audit() -> None:
    """V2-T-F8.07-01: Active exporter within TTL, classification, and row cap gets ExportGrant."""
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    sink = InMemoryAuditSink()
    enforcer = ExportPolicyEnforcer(max_export_rows=500, audit_sink=sink)
    auth = AuthContext(
        user_id="exp-1",
        tenant_id="tenant-acme",
        roles=("exporter",),
        allowed_tables=("sales.orders",),
        max_rows=200,
    )
    req = ExportRequest(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        user_id="exp-1",
        export_format="csv",
        row_count=150,
        classification="internal",
        expires_at=now + timedelta(minutes=5),
    )

    grant = enforcer.authorize_export(auth, req, now=now)
    assert grant.permitted is True
    assert grant.max_rows_applied == 200
    assert sink.events[-1].status == "permitted"


def test_v2_t_f8_07_02_role_downgrade_or_ttl_expiry_rejects_export() -> None:
    """V2-T-F8.07-02: Role downgrade, TTL expiry, or restricted classification rejects export."""
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    sink = InMemoryAuditSink()
    enforcer = ExportPolicyEnforcer(max_export_rows=500, audit_sink=sink)
    req = ExportRequest(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        user_id="exp-1",
        export_format="csv",
        row_count=50,
        classification="internal",
        expires_at=now + timedelta(minutes=5),
    )

    downgraded_auth = AuthContext(
        user_id="exp-1",
        tenant_id="tenant-acme",
        roles=("viewer",),
        allowed_tables=("sales.orders",),
    )
    with pytest.raises(AuthorizationError):
        enforcer.authorize_export(downgraded_auth, req, now=now)

    active_auth = AuthContext(
        user_id="exp-1",
        tenant_id="tenant-acme",
        roles=("exporter",),
        allowed_tables=("sales.orders",),
    )
    with pytest.raises(AuthorizationError):
        enforcer.authorize_export(active_auth, req, now=now + timedelta(minutes=10))

    restricted_req = req.model_copy(update={"classification": "restricted"})
    with pytest.raises(AuthorizationError):
        enforcer.authorize_export(active_auth, restricted_req, now=now)

    assert len(sink.events) == 3
    assert all(ev.status == "denied" for ev in sink.events)
