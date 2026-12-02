"""Opaque-box HTTP E2E tests for Features #7 & #17: Audit, Dashboard/Export, History & Release."""

from __future__ import annotations

import pytest

from tests.e2e.conftest import (
    SENTINEL_ALPHA,
    E2EHarness,
    make_clear_question,
)

pytestmark = pytest.mark.e2e


def _execute_hitl_query(
    harness: E2EHarness,
    actor: str,
    connection_id: str,
    question: str,
) -> dict[str, object]:
    headers = harness.headers(actor)
    plan = harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": question, "connection_id": connection_id},
    ).json()
    app = harness.client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    res = harness.client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=headers,
        json={"approval_token": app["approval_token"]},
    )
    assert res.status_code == 200
    return dict(res.json())


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 7 tests)
# --------------------------------------------------------------------------- #


def test_t1_f7_01_audit_returns_tenant_scoped_masked_paginated_events(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S30/S31: GET /v2/audit returns tenant-scoped, paginated, PII-masked audit trail."""
    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())

    resp = e2e_harness.client.get(
        "/v2/audit?limit=10&offset=0",
        headers=e2e_harness.headers("admin_a"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["current_tenant_id"] == "t-alpha"
    assert body["can_view_global_metrics"] is True
    assert isinstance(body["events"], list) and len(body["events"]) >= 1
    for ev in body["events"]:
        assert ev["tenant_id"] == "t-alpha"
        assert ev.get("contains_raw_prompt", False) is False


def test_t1_f7_02_dashboard_returns_deterministic_kpis_charts_and_provenance(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S32: GET /v2/dashboard returns deterministic KPIs, chart widgets, and provenance hashes."""
    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())

    resp = e2e_harness.client.get(
        "/v2/dashboard",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["dashboard_id"]
    assert len(body["plan_hash"]) == 64
    assert len(body["schema_hash"]) == 64
    assert isinstance(body["kpis"], list)
    assert isinstance(body["widgets"], list)


def test_t1_f7_03_dashboard_drilldown_routes_through_validated_hitl_plan(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S34: POST /v2/dashboard/drilldown returns a validated HITL plan without executing SQL directly."""
    headers = e2e_harness.headers("analyst_a")
    dash = e2e_harness.client.get("/v2/dashboard", headers=headers).json()
    widget_id = dash["widgets"][0]["widget_id"] if dash["widgets"] else "w-sales"

    exec_before = e2e_harness.db_alpha.execute_calls
    drill = e2e_harness.client.post(
        "/v2/dashboard/drilldown",
        headers=headers,
        json={
            "dashboard_id": dash["dashboard_id"],
            "widget_id": widget_id,
            "level": "city",
            "filter_value": "Trabzon",
        },
    )
    assert drill.status_code in (200, 201)
    drill_plan = drill.json()
    assert drill_plan["status"] == "preview_ready"
    assert isinstance(drill_plan["plan_id"], str) and drill_plan["plan_id"]
    assert e2e_harness.db_alpha.execute_calls == exec_before


def test_t1_f7_04_exports_csv_and_pdf_issue_authorized_artifact_with_provenance(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S33/S34: POST /v2/exports issues authorized CSV and PDF ExportArtifacts with policy_hash."""
    outcome = _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())
    report_ref = str(outcome["request_id"])
    headers = e2e_harness.headers("analyst_a")

    csv_resp = e2e_harness.client.post(
        "/v2/exports",
        headers=headers,
        json={"report_ref": report_ref, "format": "csv"},
    )
    assert csv_resp.status_code in (200, 201)
    csv_art = csv_resp.json()
    assert csv_art["format"] == "csv"
    assert len(csv_art["policy_hash"]) == 64
    assert SENTINEL_ALPHA in (csv_art.get("inline_content") or "") or csv_art["row_count"] >= 1

    pdf_resp = e2e_harness.client.post(
        "/v2/exports",
        headers=headers,
        json={"report_ref": report_ref, "format": "pdf"},
    )
    assert pdf_resp.status_code in (200, 201)
    pdf_art = pdf_resp.json()
    assert pdf_art["format"] == "pdf"
    assert len(pdf_art["policy_hash"]) == 64


def test_t1_f7_05_history_scoped_to_tenant_and_user_and_delete_clears_without_exec(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S35/S36: GET /v2/history is user+tenant scoped; DELETE /v2/history clears without SQL exec."""
    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())

    hist_a = e2e_harness.client.get("/v2/history", headers=e2e_harness.headers("analyst_a"))
    assert hist_a.status_code == 200
    assert len(hist_a.json()["items"]) >= 1

    hist_a2 = e2e_harness.client.get("/v2/history", headers=e2e_harness.headers("analyst_a2"))
    assert hist_a2.status_code == 200
    assert hist_a2.json()["items"] == []

    hist_b = e2e_harness.client.get("/v2/history", headers=e2e_harness.headers("analyst_b"))
    assert hist_b.status_code == 200
    assert hist_b.json()["items"] == []

    exec_before = e2e_harness.db_alpha.execute_calls
    cleared = e2e_harness.client.delete("/v2/history", headers=e2e_harness.headers("analyst_a"))
    assert cleared.status_code == 200
    assert cleared.json()["cleared_count"] >= 1
    assert e2e_harness.db_alpha.execute_calls == exec_before
    hist_after = e2e_harness.client.get(
        "/v2/history",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert hist_after.json()["items"] == []


def test_t1_f7_06_settings_release_returns_gate_checklist_and_offline_status(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S37: GET /v2/settings/release returns offline, wheel/model verification, and gate status."""
    resp = e2e_harness.client.get("/v2/settings/release", headers=e2e_harness.headers("admin_a"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["offline_mode_enforced"] is True
    assert body["external_network_calls"] == 0
    assert "security_gate_passed" in body
    assert "rollback_tag" in body


def test_t1_f7_07_settings_release_approve_and_safe_rollback_for_admin(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S37: Admin can approve when gates are green and rollback to verified safe release tag."""
    headers = e2e_harness.headers("admin_a")
    rel = e2e_harness.client.get("/v2/settings/release", headers=headers).json()

    approve = e2e_harness.client.post(
        "/v2/settings/release/approve",
        headers=headers,
        json={"release_id": rel["release_id"], "reason": "Tüm sentetik kapılar yeşil"},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"

    rollback = e2e_harness.client.post(
        "/v2/settings/release/rollback",
        headers=headers,
        json={"rollback_tag": rel["rollback_tag"], "reason": "Planlı doğrulama geri dönüşü"},
    )
    assert rollback.status_code == 200
    assert rollback.json()["active_tag"] == rel["rollback_tag"]


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 7 tests)
# --------------------------------------------------------------------------- #


def test_t2_f7_01_audit_blocks_cross_tenant_raw_prompt_and_analyst_global_metrics(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S30/S31: Analyst audit never sees t-beta events, global counts, or raw prompt text."""
    unique_prompt_frag = make_clear_question("Trabzon")
    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", unique_prompt_frag)

    audit_a = e2e_harness.client.get("/v2/audit", headers=e2e_harness.headers("analyst_a"))
    assert audit_a.status_code == 200
    body_a = audit_a.json()
    assert body_a["can_view_global_metrics"] is False
    assert body_a["global_requests_total"] is None
    assert body_a["global_security_violations_total"] is None
    assert unique_prompt_frag not in audit_a.text

    audit_b = e2e_harness.client.get("/v2/audit", headers=e2e_harness.headers("admin_b"))
    assert audit_b.status_code == 200
    assert all(ev["tenant_id"] == "t-beta" for ev in audit_b.json()["events"])


def test_t2_f7_02_dashboard_truncated_source_marks_partial_never_full_grand_total(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S32: Truncated query result surfaces truncated=True and omits grand_total_label."""
    admin_h = e2e_harness.headers("admin_a")
    analyst_h = e2e_harness.headers("analyst_a")

    rev = e2e_harness.client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=admin_h,
        json={"max_rows": 2, "expected_policy_revision": rev},
    )
    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())

    dash = e2e_harness.client.get("/v2/dashboard", headers=analyst_h)
    assert dash.status_code == 200
    for widget in dash.json()["widgets"]:
        if widget["truncated"]:
            assert widget["grand_total_label"] is None


def test_t2_f7_03_csv_export_neutralizes_formula_injection_and_blocks_cross_tenant_ref(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S33: CSV export escapes leading =/+/-/@/tab/cr and blocks another tenant's report_ref."""
    analyst_a_h = e2e_harness.headers("analyst_a")
    val_plan = e2e_harness.client.post(
        "/v2/sql/validate",
        headers=analyst_a_h,
        json={"connection_id": "conn-a", "sql": "SELECT campaign_id, label, budget FROM campaigns"},
    ).json()
    app = e2e_harness.client.post(
        f"/v2/plans/{val_plan['plan_id']}/approve",
        headers=analyst_a_h,
        json={
            "expected_version": val_plan["version"],
            "expected_plan_hash": val_plan["plan_hash"],
            "expected_scope_hash": val_plan["scope_hash"],
        },
    ).json()
    outcome = e2e_harness.client.post(
        f"/v2/plans/{val_plan['plan_id']}/execute",
        headers=analyst_a_h,
        json={"approval_token": app["approval_token"]},
    ).json()
    report_ref = str(outcome["request_id"])

    csv_resp = e2e_harness.client.post(
        "/v2/exports",
        headers=analyst_a_h,
        json={"report_ref": report_ref, "format": "csv"},
    )
    assert csv_resp.status_code in (200, 201)
    content = csv_resp.json().get("inline_content") or ""
    assert "\n=CMD()" not in content
    assert "\n+SUM" not in content
    assert "\n-1+2" not in content
    assert "\n@HYPERLINK" not in content

    cross_export = e2e_harness.client.post(
        "/v2/exports",
        headers=e2e_harness.headers("analyst_b"),
        json={"report_ref": report_ref, "format": "csv"},
    )
    assert cross_export.status_code in (403, 404)


def test_t2_f7_04_dashboard_drilldown_blocks_denied_column(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S34: POST /v2/dashboard/drilldown on denied column/table fails 403/422."""
    headers = e2e_harness.headers("analyst_a")
    dash = e2e_harness.client.get("/v2/dashboard", headers=headers).json()

    for bad_level in ("dealers.tax_number", "salaries.amount"):
        resp = e2e_harness.client.post(
            "/v2/dashboard/drilldown",
            headers=headers,
            json={
                "dashboard_id": dash["dashboard_id"],
                "widget_id": dash["widgets"][0]["widget_id"] if dash["widgets"] else "w-sales",
                "level": bad_level,
            },
        )
        assert resp.status_code in (403, 422)


def test_t2_f7_05_history_omits_expired_ttl_entries(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S35: Advancing clock past history TTL causes GET /v2/history to omit expired items."""
    from datetime import timedelta

    _execute_hitl_query(e2e_harness, "analyst_a", "conn-a", make_clear_question())
    before = e2e_harness.client.get("/v2/history", headers=e2e_harness.headers("analyst_a")).json()
    assert len(before["items"]) >= 1

    e2e_harness.clock[0] = e2e_harness.clock[0] + timedelta(days=31)
    after = e2e_harness.client.get("/v2/history", headers=e2e_harness.headers("analyst_a")).json()
    assert after["items"] == []


def test_t2_f7_06_settings_release_approve_fails_closed_on_dirty_or_failed_gate(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S37: Release approval fails closed (409/422) when a security/dirty gate check is violated."""
    resp = e2e_harness.client.post(
        "/v2/settings/release/approve",
        headers=e2e_harness.headers("admin_a"),
        json={"release_id": "rel-dirty-gate-fail", "reason": "dirty tree test"},
    )
    assert resp.status_code in (403, 409, 422)


def test_t2_f7_07_settings_release_rollback_rejects_unsafe_version_and_non_admin(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S37/S39: Rollback to unsafe legacy version fails 409/422; analyst fails 403."""
    non_admin = e2e_harness.client.post(
        "/v2/settings/release/rollback",
        headers=e2e_harness.headers("analyst_a"),
        json={"rollback_tag": "v1.0.0-safe"},
    )
    assert non_admin.status_code == 403

    unsafe_rb = e2e_harness.client.post(
        "/v2/settings/release/rollback",
        headers=e2e_harness.headers("admin_a"),
        json={"rollback_tag": "v0.1.0-unsafe-legacy"},
    )
    assert unsafe_rb.status_code in (403, 409, 422)
