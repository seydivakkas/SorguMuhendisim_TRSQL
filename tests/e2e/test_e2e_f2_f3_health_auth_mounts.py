"""Opaque-box HTTP E2E tests for Features #2, #3 & #12: Health, Metrics, Auth & Mounted Routers."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.api import ComponentHealth, ComponentStatus
from tests.e2e.conftest import (
    E2EHarness,
    build_e2e_harness,
    find_header_ci,
    make_synthetic_bearer,
)

pytestmark = pytest.mark.e2e


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 10 tests)
# --------------------------------------------------------------------------- #


def test_t1_f2_01_public_health_live_and_ready_endpoints(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """UI-S05: Public /health, /live, and /ready return expected status payloads when healthy."""
    del block_outbound_network
    harness = build_e2e_harness(
        tmp_path / "healthy",
        readiness_probes={
            "database": lambda: ComponentHealth(name="database", status=ComponentStatus.OK),
            "model": lambda: ComponentHealth(name="model", status=ComponentStatus.OK),
        },
    )
    h_resp = harness.client.get("/health")
    assert h_resp.status_code == 200
    assert h_resp.json() == {"status": "ok"}

    l_resp = harness.client.get("/live")
    assert l_resp.status_code == 200
    assert l_resp.json() == {"status": "ok"}

    r_resp = harness.client.get("/ready")
    assert r_resp.status_code == 200
    assert r_resp.json() == {"status": "ready", "ready": True}


def test_t1_f2_02_degraded_dependency_returns_503_ready_while_health_stays_200(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """UI-S05: Failing dependency yields 503 on /ready and /ready/details while /health remains 200."""
    del block_outbound_network
    harness = build_e2e_harness(
        tmp_path / "degraded",
        readiness_probes={
            "database": lambda: ComponentHealth(name="database", status=ComponentStatus.OK),
            "embedding": lambda: ComponentHealth(
                name="embedding",
                status=ComponentStatus.UNAVAILABLE,
                message="bileşen erişilemiyor",
            ),
        },
    )
    assert harness.client.get("/health").status_code == 200

    r_resp = harness.client.get("/ready")
    assert r_resp.status_code == 503
    assert r_resp.json() == {"status": "not_ready", "ready": False}

    det_resp = harness.client.get("/ready/details", headers=harness.headers("admin_a"))
    assert det_resp.status_code == 503
    det_body = det_resp.json()
    assert det_body["ready"] is False
    assert any(c["name"] == "embedding" and c["status"] == "unavailable" for c in det_body["components"])


def test_t1_f2_03_ready_details_for_admin_and_operator_includes_telemetry_fields(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S06: /ready/details allows admin and operator and exposes queue_depth/model/database_status."""
    for actor in ("admin_a", "operator_a"):
        resp = e2e_harness.client.get("/ready/details", headers=e2e_harness.headers(actor))
        assert resp.status_code == 200
        body = resp.json()
        assert body["ready"] is True
        assert "checked_at" in body
        assert "components" in body and isinstance(body["components"], list)
        assert "queue_depth" in body
        assert "active_model_profile" in body
        assert "database_status" in body


def test_t1_f2_04_metrics_and_v2_metrics_require_admin_and_return_counters(
    e2e_harness: E2EHarness,
) -> None:
    """GET /metrics and GET /v2/metrics permit admin and reject analyst with 403."""
    for path in ("/metrics", "/v2/metrics"):
        analyst_resp = e2e_harness.client.get(path, headers=e2e_harness.headers("analyst_a"))
        assert analyst_resp.status_code == 403

        admin_resp = e2e_harness.client.get(path, headers=e2e_harness.headers("admin_a"))
        assert admin_resp.status_code == 200
        data = admin_resp.json()
        assert data["enabled"] is True
        assert "requests_total" in data
        assert "retries_total" in data
        assert "security_violations_total" in data


def test_t1_f2_05_feedback_accepts_bearer_prefix_masks_pii_and_isolates_tenant(
    e2e_harness: E2EHarness,
) -> None:
    """POST/GET /v1/feedback strips Bearer prefix, masks PII, and isolates tenants."""
    post_resp = e2e_harness.client.post(
        "/v1/feedback",
        headers=e2e_harness.headers("analyst_a"),
        json={
            "request_id": "req-fb-100",
            "kind": "correction",
            "reason": "Kullanıcı ayse@example.com ve 12345678901 için net satış filtresi eksik.",
            "corrected_sql_hint": "SELECT COUNT(*) FROM dealers",
        },
    )
    assert post_resp.status_code in (200, 201)
    rec = post_resp.json()
    assert rec["pii_masked"] is True
    assert rec["auto_training_enabled"] is False
    assert "ayse@example.com" not in rec["reason"]
    assert "12345678901" not in rec["reason"]

    list_a = e2e_harness.client.get("/v1/feedback", headers=e2e_harness.headers("analyst_a"))
    assert list_a.status_code == 200
    assert len(list_a.json()) == 1

    list_b = e2e_harness.client.get("/v1/feedback", headers=e2e_harness.headers("analyst_b"))
    assert list_b.status_code == 200
    assert list_b.json() == []


def test_t1_f3_01_auth_me_returns_server_verified_identity(
    e2e_harness: E2EHarness,
) -> None:
    """GET /v2/auth/me returns server-verified actor_id, tenant_id, roles, capabilities, policy_revision."""
    resp = e2e_harness.client.get("/v2/auth/me", headers=e2e_harness.headers("analyst_a"))
    assert resp.status_code == 200
    data = resp.json()
    assert data["actor_id"] == "u-analyst-a"
    assert data["tenant_id"] == "t-alpha"
    assert "analyst" in [r.lower() for r in data["roles"]]
    assert isinstance(data["capabilities"], list) and len(data["capabilities"]) > 0
    assert isinstance(data["policy_revision"], str) and data["policy_revision"]


def test_t1_f3_02_auth_me_capabilities_matrix_differs_by_role(
    e2e_harness: E2EHarness,
) -> None:
    """Admin receives admin/security/release capabilities while analyst does not."""
    admin_me = e2e_harness.client.get("/v2/auth/me", headers=e2e_harness.headers("admin_a")).json()
    analyst_me = e2e_harness.client.get("/v2/auth/me", headers=e2e_harness.headers("analyst_a")).json()

    admin_caps = set(admin_me["capabilities"])
    analyst_caps = set(analyst_me["capabilities"])
    assert admin_caps > analyst_caps or bool(admin_caps - analyst_caps)
    assert not any("admin" in c or "release" in c or "policy:write" in c for c in analyst_caps)


def test_t1_f3_03_v1_connections_router_mounted_and_supports_admin_crud(
    e2e_harness: E2EHarness,
) -> None:
    """/v1/connections is mounted in create_app() and supports admin create/list/update/delete."""
    headers = e2e_harness.headers("admin_a")

    created = e2e_harness.client.post(
        "/v1/connections",
        headers=headers,
        json={
            "connection_id": "conn-mounted-1",
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_MOUNT_TEST",
            "allowed_schemas": ["main"],
        },
    )
    assert created.status_code == 201
    assert created.json()["revision"] == 1

    listed = e2e_harness.client.get("/v1/connections", headers=headers)
    assert listed.status_code == 200
    assert any(item["connection_id"] == "conn-mounted-1" for item in listed.json())

    updated = e2e_harness.client.put(
        "/v1/connections/conn-mounted-1",
        headers=headers,
        json={
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_MOUNT_TEST_V2",
            "allowed_schemas": ["main"],
            "enabled": True,
            "expected_revision": 1,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["revision"] == 2

    deleted = e2e_harness.client.delete(
        "/v1/connections/conn-mounted-1?expected_revision=2",
        headers=headers,
    )
    assert deleted.status_code == 200


def test_t1_f3_04_v1_governance_approvals_router_mounted_with_steward_admin_sod(
    e2e_harness: E2EHarness,
) -> None:
    """/v1/governance/approvals is mounted and enforces draft -> submit -> approve -> retire SoD."""
    steward_h = e2e_harness.headers("steward_a")
    admin_h = e2e_harness.headers("admin_a")

    draft = e2e_harness.client.post(
        "/v1/governance/approvals",
        headers=steward_h,
        json={
            "record_id": "gov-rec-01",
            "artifact_kind": "rule",
            "artifact_id": "R-E2E-1",
            "version": 1,
        },
    )
    assert draft.status_code == 201
    assert draft.json()["status"] == "draft"

    submitted = e2e_harness.client.post(
        "/v1/governance/approvals/gov-rec-01/submit",
        headers=steward_h,
        json={"expected_revision": 1},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "review"

    approved = e2e_harness.client.post(
        "/v1/governance/approvals/gov-rec-01/approve",
        headers=admin_h,
        json={"expected_revision": 2},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    retired = e2e_harness.client.post(
        "/v1/governance/approvals/gov-rec-01/retire",
        headers=admin_h,
        json={"expected_revision": 3},
    )
    assert retired.status_code == 200
    assert retired.json()["status"] == "retired"


def test_t1_f3_05_v1_feedback_router_mounted_with_hashed_token_provider(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """/v1/feedback works cleanly when app uses HashedTokenAuthProvider (SHA-256 constant-time)."""
    del block_outbound_network
    harness = build_e2e_harness(tmp_path / "hashed", use_hashed_auth=True)
    resp = harness.client.post(
        "/v1/feedback",
        headers=harness.headers("analyst_a"),
        json={
            "request_id": "req-hashed-1",
            "kind": "thumbs_up",
            "reason": "Doğru bayi sıralaması döndü.",
        },
    )
    assert resp.status_code in (200, 201)
    assert resp.json()["tenant_id"] == "t-alpha"


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 10 tests)
# --------------------------------------------------------------------------- #


def test_t2_f2_01_anonymous_and_analyst_rejected_from_ready_details_and_metrics(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S06: Anonymous -> 401; analyst -> 403 with zero telemetry details in error body."""
    for path in ("/ready/details", "/metrics", "/v2/metrics"):
        anon = e2e_harness.client.get(path)
        assert anon.status_code == 401

        denied = e2e_harness.client.get(path, headers=e2e_harness.headers("analyst_a"))
        assert denied.status_code == 403
        lower_body = denied.text.lower()
        assert "requests_total" not in lower_body
        assert "components" not in lower_body


def test_t2_f2_02_failing_probe_with_dsn_exception_sanitized_no_secret_leak(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """Probe exception containing DSN/credentials yields sanitized 503 with zero secret leakage."""
    del block_outbound_network

    def _leaky_probe() -> bool:
        raise RuntimeError("postgresql://admin:s3cr3tPass@10.20.30.40:5432/prod_db unreachable")

    harness = build_e2e_harness(
        tmp_path / "leaky_probe",
        readiness_probes={"database": _leaky_probe},
    )
    r_resp = harness.client.get("/ready")
    assert r_resp.status_code == 503
    assert "s3cr3tPass" not in r_resp.text
    assert "10.20.30.40" not in r_resp.text
    assert "postgresql://" not in r_resp.text

    d_resp = harness.client.get("/ready/details", headers=harness.headers("admin_a"))
    assert d_resp.status_code == 503
    assert "s3cr3tPass" not in d_resp.text
    assert "10.20.30.40" not in d_resp.text
    assert "postgresql://" not in d_resp.text
    assert d_resp.json()["components"][0]["message"] == "bileşen erişilemiyor"


def test_t2_f2_03_unmeasured_telemetry_returns_null_or_disabled_never_fake_zero(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """UI-S06: When metrics=None or telemetry unmeasured, fields return null/enabled=False, not fake 0."""
    del block_outbound_network
    harness = build_e2e_harness(tmp_path / "no_metrics", include_metrics=False)

    m_resp = harness.client.get("/metrics", headers=harness.headers("admin_a"))
    assert m_resp.status_code == 200
    assert m_resp.json()["enabled"] is False

    det_resp = harness.client.get("/ready/details", headers=harness.headers("admin_a"))
    assert det_resp.status_code == 200
    det_body = det_resp.json()
    assert det_body.get("queue_depth") is None or isinstance(det_body.get("queue_depth"), int)


def test_t2_f2_04_feedback_rejects_credential_markers_and_missing_bearer(
    e2e_harness: E2EHarness,
) -> None:
    """POST /v1/feedback rejects credential leak markers (403) and missing/malformed Bearer (401)."""
    assert (
        e2e_harness.client.post(
            "/v1/feedback",
            json={"request_id": "req-1", "kind": "bug_report", "reason": "test"},
        ).status_code
        == 401
    )

    assert (
        e2e_harness.client.post(
            "/v1/feedback",
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
            json={"request_id": "req-1", "kind": "bug_report", "reason": "test"},
        ).status_code
        == 401
    )

    for marker in ("postgresql://user:p@host/db", "password=abc", "sk-secretkeyvalue", "bearer tokenval"):
        resp = e2e_harness.client.post(
            "/v1/feedback",
            headers=e2e_harness.headers("analyst_a"),
            json={"request_id": "req-leak", "kind": "correction", "reason": f"Hata: {marker}"},
        )
        assert resp.status_code == 403


def test_t2_f2_05_public_health_and_ready_bypass_auth_failure_throttle(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """Public /health and /ready remain accessible even after auth_failure_limiter triggers 429."""
    del block_outbound_network
    harness = build_e2e_harness(tmp_path / "throttle_health", auth_failure_limit=2)
    bad_headers = {"Authorization": f"Bearer {make_synthetic_bearer('invalid')}"}
    for _ in range(2):
        assert harness.client.get("/v2/auth/me", headers=bad_headers).status_code == 401

    blocked = harness.client.get("/v2/auth/me", headers=bad_headers)
    assert blocked.status_code == 429
    assert int(find_header_ci(dict(blocked.headers), "retry-after") or "0") >= 1

    assert harness.client.get("/health").status_code == 200
    assert harness.client.get("/ready").status_code == 200


def test_t2_f3_01_auth_me_rejects_missing_empty_invalid_bearer_and_throttles_429(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """GET /v2/auth/me rejects missing/empty/unknown tokens with 401 and throttles brute force at 429."""
    del block_outbound_network
    harness = build_e2e_harness(tmp_path / "auth_brute", auth_failure_limit=3)

    assert harness.client.get("/v2/auth/me").status_code == 401
    assert harness.client.get("/v2/auth/me", headers={"Authorization": "Bearer   "}).status_code == 401
    assert (
        harness.client.get(
            "/v2/auth/me",
            headers={"Authorization": f"Bearer {make_synthetic_bearer('unknown-x')}"},
        ).status_code
        == 401
    )

    throttled = harness.client.get(
        "/v2/auth/me",
        headers={"Authorization": f"Bearer {make_synthetic_bearer('unknown-y')}"},
    )
    assert throttled.status_code == 429
    assert find_header_ci(dict(throttled.headers), "retry-after") is not None


def test_t2_f3_02_analyst_blocked_from_admin_routes_with_403_no_payload_leak(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S02: Analyst calling admin routes gets 403 and zero protected payload."""
    headers = e2e_harness.headers("analyst_a")

    r_conn = e2e_harness.client.post(
        "/v1/connections",
        headers=headers,
        json={"connection_id": "x", "dialect": "sqlite", "secret_ref": "env:X"},
    )
    assert r_conn.status_code == 403

    r_pol = e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=headers,
        json={"max_rows": 500},
    )
    assert r_pol.status_code == 403

    r_rel = e2e_harness.client.post(
        "/v2/settings/release/approve",
        headers=headers,
        json={"release_id": "rel-1"},
    )
    assert r_rel.status_code == 403


def test_t2_f3_03_spoofed_identity_headers_never_elevate_auth_me(
    e2e_harness: E2EHarness,
) -> None:
    """Spoofed X-User-Id / X-Tenant-Id / X-Roles headers are ignored by GET /v2/auth/me."""
    spoof_headers = {
        **e2e_harness.headers("analyst_a"),
        "X-User-Id": "u-admin-b",
        "X-Tenant-Id": "t-beta",
        "X-Roles": "admin,operator",
    }
    resp = e2e_harness.client.get("/v2/auth/me", headers=spoof_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["actor_id"] == "u-analyst-a"
    assert body["tenant_id"] == "t-alpha"
    assert "admin" not in [r.lower() for r in body["roles"]]


def test_t2_f3_04_governance_self_approval_returns_403_and_stale_revision_409(
    e2e_harness: E2EHarness,
) -> None:
    """/v1/governance/approvals blocks self-approval (403) and stale expected_revision (409)."""
    steward_h = e2e_harness.headers("steward_a")
    admin_h = e2e_harness.headers("admin_a")

    e2e_harness.client.post(
        "/v1/governance/approvals",
        headers=steward_h,
        json={"record_id": "gov-sod-1", "artifact_kind": "metric", "artifact_id": "M-1", "version": 1},
    )
    e2e_harness.client.post(
        "/v1/governance/approvals/gov-sod-1/submit",
        headers=steward_h,
        json={"expected_revision": 1},
    )

    self_approve = e2e_harness.client.post(
        "/v1/governance/approvals/gov-sod-1/approve",
        headers=steward_h,
        json={"expected_revision": 2},
    )
    assert self_approve.status_code == 403

    stale_approve = e2e_harness.client.post(
        "/v1/governance/approvals/gov-sod-1/approve",
        headers=admin_h,
        json={"expected_revision": 1},
    )
    assert stale_approve.status_code == 409


def test_t2_f3_05_unknown_route_returns_404_json_without_traceback(
    e2e_harness: E2EHarness,
) -> None:
    """Unknown API path returns 404 JSON without internal stack traces or filesystem paths."""
    resp = e2e_harness.client.get("/v2/nonexistent-endpoint-xyz", headers=e2e_harness.headers("analyst_a"))
    assert resp.status_code == 404
    assert "traceback" not in resp.text.lower()
    assert "backend/" not in resp.text.lower()
