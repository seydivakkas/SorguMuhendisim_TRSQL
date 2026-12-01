"""Tests for V2/F9.09 saveable versioned dashboards and role-revocation refresh blocking."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core import AuthContext, AuthorizationError
from backend.result_engine import DashboardConflictError, DashboardStore, DashboardWidgetRef


def _auth(roles: tuple[str, ...] = ("analyst",), tenant_id: str = "tenant-acme") -> AuthContext:
    return AuthContext(
        user_id="u-1",
        tenant_id=tenant_id,
        roles=frozenset(roles),
        allowed_tables=frozenset({"sales.orders"}),
    )


def test_v2_t_f9_09_01_saved_dashboard_updates_version_cleanly() -> None:
    """V2-T-F9.09-01: Creating and updating a saved dashboard increments version cleanly."""
    store = DashboardStore()
    auth = _auth()
    scope_hash = "a" * 64
    w1 = DashboardWidgetRef(
        widget_id="w-sales",
        title="Net Satış",
        query_reference="q-net-sales",
        chart_kind="kpi",
        metric_versions=("m_net_sales@v2",),
    )

    v1 = store.save_or_update(
        auth=auth,
        scope_hash=scope_hash,
        dashboard_id="dash-exec",
        title="Yönetici Özeti",
        widgets=(w1,),
        allowed_roles=("analyst",),
        now=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
    )
    assert v1.version == 1

    w2 = DashboardWidgetRef(
        widget_id="w-trend",
        title="Aylık Trend",
        query_reference="q-monthly-trend",
        chart_kind="line",
    )
    v2 = store.save_or_update(
        auth=auth,
        scope_hash=scope_hash,
        dashboard_id="dash-exec",
        title="Yönetici Özeti v2",
        widgets=(w1, w2),
        allowed_roles=("analyst",),
        expected_version=1,
        now=datetime(2026, 5, 1, 10, 5, tzinfo=UTC),
    )
    assert v2.version == 2
    assert len(v2.widgets) == 2

    with pytest.raises(DashboardConflictError):
        store.save_or_update(
            auth=auth,
            scope_hash=scope_hash,
            dashboard_id="dash-exec",
            title="Çakışma",
            widgets=(w1,),
            expected_version=1,
        )


def test_v2_t_f9_09_02_role_revocation_or_policy_drift_closes_saved_dashboard_access() -> None:
    """V2-T-F9.09-02: Revoking caller role or switching tenant blocks dashboard refresh."""
    store = DashboardStore()
    auth_analyst = _auth(("analyst",))
    scope_hash = "a" * 64

    store.save_or_update(
        auth=auth_analyst,
        scope_hash=scope_hash,
        dashboard_id="dash-exec",
        title="Yönetici Özeti",
        widgets=(
            DashboardWidgetRef(
                widget_id="w-sales",
                title="Net Satış",
                query_reference="q-net-sales",
                chart_kind="kpi",
            ),
        ),
        allowed_roles=("analyst",),
    )

    ok_refresh = store.refresh(dashboard_id="dash-exec", auth=auth_analyst, scope_hash=scope_hash)
    assert ok_refresh.widget_ids == ("w-sales",)
    assert ok_refresh.requires_l6_l7_per_widget is True

    # Role revoked -> cannot access or refresh saved dashboard anymore
    with pytest.raises(AuthorizationError):
        store.refresh(dashboard_id="dash-exec", auth=_auth(("viewer",)), scope_hash=scope_hash)

    # Cross-tenant access -> denied
    with pytest.raises(AuthorizationError):
        store.refresh(
            dashboard_id="dash-exec",
            auth=_auth(("analyst",), tenant_id="tenant-other"),
            scope_hash=scope_hash,
        )
