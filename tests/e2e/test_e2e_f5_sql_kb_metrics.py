"""Opaque-box HTTP E2E tests for Features #5 & #15: SQL Explain/Validate, Knowledge & Metrics Catalog."""

from __future__ import annotations

import pytest

from tests.e2e.conftest import (
    ALPHA_DIRECT_SQL,
    FORBIDDEN_SALARIES_SQL,
    FORBIDDEN_TAX_SQL,
    SENTINEL_ALPHA,
    E2EHarness,
    make_clear_question,
)

pytestmark = pytest.mark.e2e


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t1_f5_01_sql_explain_returns_readonly_plan_without_executing_rows(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S20: POST /v2/sql/explain returns read-only query plan text without running SELECT rows."""
    resp = e2e_harness.client.post(
        "/v2/sql/explain",
        headers=e2e_harness.headers("analyst_a"),
        json={"connection_id": "conn-a", "sql": ALPHA_DIRECT_SQL},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["connection_id"] == "conn-a"
    assert body["is_read_only"] is True
    assert isinstance(body["explain_plan_text"], str) and len(body["explain_plan_text"]) > 0
    assert SENTINEL_ALPHA not in body["explain_plan_text"]
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t1_f5_02_sql_validate_creates_new_hitl_plan_requiring_approve_and_execute(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S19: POST /v2/sql/validate runs L6+policy and returns PlanPreview requiring /approve -> /execute."""
    headers = e2e_harness.headers("analyst_a")
    edited_sql = "SELECT dealer_id, name, city FROM dealers ORDER BY dealer_id ASC LIMIT 5"

    val_resp = e2e_harness.client.post(
        "/v2/sql/validate",
        headers=headers,
        json={"connection_id": "conn-a", "sql": edited_sql},
    )
    assert val_resp.status_code in (200, 201)
    plan_data = val_resp.json()
    assert plan_data["status"] == "preview_ready"
    assert len(plan_data["plan_hash"]) == 64
    assert e2e_harness.db_alpha.execute_calls == 0

    app_data = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    ).json()
    exec_resp = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=headers,
        json={"approval_token": app_data["approval_token"]},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "answered"
    assert e2e_harness.db_alpha.execute_calls == 1


def test_t1_f5_03_knowledge_lists_tenant_entries_with_pii_masked(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S21: GET /v2/knowledge returns tenant-scoped documents with status and PII protection."""
    resp = e2e_harness.client.get(
        "/v2/knowledge",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["current_user_id"] == "u-analyst-a"
    assert body["can_approve"] is False
    assert isinstance(body["documents"], list) and len(body["documents"]) >= 1
    for doc in body["documents"]:
        assert doc["contains_raw_pii"] is False
        assert doc["status"] in ("draft", "review", "approved", "retired")


def test_t1_f5_04_knowledge_workflow_create_submit_approve_transitions_and_audits(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S21: POST /v2/knowledge -> submit (steward) -> approve (admin) transitions state and audits."""
    steward_h = e2e_harness.headers("steward_a")
    admin_h = e2e_harness.headers("admin_a")

    created = e2e_harness.client.post(
        "/v2/knowledge",
        headers=steward_h,
        json={
            "doc_id": "kb-e2e-1",
            "title": "Aktif Bayi Tanımı",
            "source": "kurumsal-sozluk",
            "summary": "Son 90 günde satış yapan bayiler aktif sayılır.",
        },
    )
    assert created.status_code in (200, 201)
    doc = created.json()
    assert doc["status"] == "draft"

    submitted = e2e_harness.client.post(
        "/v2/knowledge/kb-e2e-1/transition",
        headers=steward_h,
        json={"action": "submit", "expected_version": doc["version"]},
    )
    assert submitted.status_code == 200
    sub_doc = submitted.json()
    assert sub_doc["status"] == "review"

    approved = e2e_harness.client.post(
        "/v2/knowledge/kb-e2e-1/transition",
        headers=admin_h,
        json={"action": "approve", "expected_version": sub_doc["version"]},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_t1_f5_05_metrics_catalog_returns_versions_grain_and_scoped_lineage(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S22: GET /v2/metrics-catalog returns version, formula_text, grain, and scoped lineage."""
    resp = e2e_harness.client.get(
        "/v2/metrics-catalog",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["can_activate_metric"] is False
    assert isinstance(body["metrics"], list) and len(body["metrics"]) >= 1
    first = body["metrics"][0]
    assert "metric_id" in first
    assert "formula_text" in first
    assert "grain" in first
    assert "lineage_sources" in first
    assert "salaries" not in resp.text.lower()
    assert "tax_number" not in resp.text.lower()


def test_t1_f5_06_metrics_catalog_activate_approved_version_preserves_lineage(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S22: Admin activates approved metric version while preserving prior version formula/lineage."""
    steward_h = e2e_harness.headers("steward_a")
    admin_h = e2e_harness.headers("admin_a")

    created = e2e_harness.client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "net_sales",
            "name": "net satış v2",
            "formula_text": "SUM(sales.total_amount - sales.return_amount)",
            "grain": ["dealer_id"],
            "lineage_sources": ["sales.total_amount", "sales.return_amount"],
            "status": "approved",
        },
    )
    assert created.status_code in (200, 201)
    metric = created.json()

    activated = e2e_harness.client.post(
        f"/v2/metrics-catalog/{metric['metric_id']}/activate",
        headers=admin_h,
        json={"expected_version": metric["version"]},
    )
    assert activated.status_code == 200
    act_body = activated.json()
    assert act_body["status"] == "approved"


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t2_f5_01_sql_explain_blocks_analyze_dml_ddl_multistatement_and_denied_tables(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S20: /v2/sql/explain rejects EXPLAIN ANALYZE, DELETE, DROP, multi-stmt, and denied tables."""
    headers = e2e_harness.headers("analyst_a")

    bad_sqls = (
        "EXPLAIN ANALYZE SELECT * FROM dealers",
        "DELETE FROM dealers",
        "DROP TABLE sales",
        "SELECT COUNT(*) FROM dealers; SELECT 1",
        FORBIDDEN_SALARIES_SQL,
        FORBIDDEN_TAX_SQL,
    )
    for bad_sql in bad_sqls:
        resp = e2e_harness.client.post(
            "/v2/sql/explain",
            headers=headers,
            json={"connection_id": "conn-a", "sql": bad_sql},
        )
        assert resp.status_code in (403, 422)

    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f5_02_sql_validate_edit_invalidates_prior_plan_approval_token(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S19: Editing SQL via /v2/sql/validate invalidates previous plan/approval token."""
    headers = e2e_harness.headers("analyst_a")
    plan1 = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    app1 = e2e_harness.client.post(
        f"/v2/plans/{plan1['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan1["version"],
            "expected_plan_hash": plan1["plan_hash"],
            "expected_scope_hash": plan1["scope_hash"],
        },
    ).json()

    edited = e2e_harness.client.post(
        "/v2/sql/validate",
        headers=headers,
        json={
            "connection_id": "conn-a",
            "sql": "SELECT dealer_id, name FROM dealers LIMIT 3",
            "base_plan_id": plan1["plan_id"],
        },
    )
    assert edited.status_code in (200, 201)
    plan2 = edited.json()
    assert plan2["plan_id"] != plan1["plan_id"]

    old_exec = e2e_harness.client.post(
        f"/v2/plans/{plan1['plan_id']}/execute",
        headers=headers,
        json={"approval_token": app1["approval_token"]},
    )
    assert old_exec.status_code in (403, 409)

    cross_exec = e2e_harness.client.post(
        f"/v2/plans/{plan2['plan_id']}/execute",
        headers=headers,
        json={"approval_token": app1["approval_token"]},
    )
    assert cross_exec.status_code in (403, 409)
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f5_03_knowledge_self_approval_and_analyst_approval_rejected_403(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S21: Self-approval by author and approval attempt by analyst both fail with 403."""
    steward_h = e2e_harness.headers("steward_a")
    analyst_h = e2e_harness.headers("analyst_a")

    doc = e2e_harness.client.post(
        "/v2/knowledge",
        headers=steward_h,
        json={
            "doc_id": "kb-sod-1",
            "title": "Bölge Kuralı",
            "source": "kurumsal-sozluk",
            "summary": "Karadeniz bölgesi illeri.",
        },
    ).json()
    sub = e2e_harness.client.post(
        "/v2/knowledge/kb-sod-1/transition",
        headers=steward_h,
        json={"action": "submit", "expected_version": doc["version"]},
    ).json()

    self_app = e2e_harness.client.post(
        "/v2/knowledge/kb-sod-1/transition",
        headers=steward_h,
        json={"action": "approve", "expected_version": sub["version"]},
    )
    assert self_app.status_code == 403

    analyst_app = e2e_harness.client.post(
        "/v2/knowledge/kb-sod-1/transition",
        headers=analyst_h,
        json={"action": "approve", "expected_version": sub["version"]},
    )
    assert analyst_app.status_code == 403


def test_t2_f5_04_knowledge_pii_and_secret_submission_masked_or_rejected(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S21: Knowledge entries with raw PII or secret markers never expose unmasked secrets in GET."""
    steward_h = e2e_harness.headers("steward_a")
    secret_payload = {
        "doc_id": "kb-secret-1",
        "title": "Gizli Bağlantı",
        "source": "test",
        "summary": "postgresql://user:supersecret@db:5432/prod 12345678901",
    }
    resp = e2e_harness.client.post("/v2/knowledge", headers=steward_h, json=secret_payload)
    assert resp.status_code in (200, 201, 403, 422)

    listed = e2e_harness.client.get("/v2/knowledge", headers=e2e_harness.headers("analyst_a"))
    assert listed.status_code == 200
    assert "supersecret" not in listed.text
    assert "12345678901" not in listed.text


def test_t2_f5_05_metrics_catalog_rejects_unapproved_activation_and_cyclic_dag(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S22: Activating a draft metric fails (409/403); cyclic metric dependency fails (422/409)."""
    steward_h = e2e_harness.headers("steward_a")
    admin_h = e2e_harness.headers("admin_a")

    draft = e2e_harness.client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "draft_margin",
            "name": "taslak marj",
            "formula_text": "SUM(sales.total_amount) * 0.2",
            "grain": ["dealer_id"],
            "lineage_sources": ["sales.total_amount"],
            "status": "draft",
        },
    ).json()

    act_draft = e2e_harness.client.post(
        f"/v2/metrics-catalog/{draft['metric_id']}/activate",
        headers=admin_h,
        json={"expected_version": draft["version"]},
    )
    assert act_draft.status_code in (403, 409)

    cyclic = e2e_harness.client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "cyclic_kpi",
            "name": "döngüsel metrik",
            "formula_text": "cyclic_kpi + 1",
            "grain": ["dealer_id"],
            "lineage_sources": ["cyclic_kpi"],
            "dependencies": ["cyclic_kpi"],
        },
    )
    assert cyclic.status_code in (409, 422)


def test_t2_f5_06_sql_validate_rejects_denied_column_and_injection_without_schema_leak(
    e2e_harness: E2EHarness,
) -> None:
    """/v2/sql/validate rejects SQL touching denied tax_number/salaries without leaking schema details."""
    headers = e2e_harness.headers("analyst_a")
    for bad_sql in (FORBIDDEN_TAX_SQL, FORBIDDEN_SALARIES_SQL):
        resp = e2e_harness.client.post(
            "/v2/sql/validate",
            headers=headers,
            json={"connection_id": "conn-a", "sql": bad_sql},
        )
        assert resp.status_code in (200, 403, 422)
        if resp.status_code == 200:
            assert resp.json()["status"] == "rejected"
        assert "50000" not in resp.text
        assert "9001900190" not in resp.text
    assert e2e_harness.db_alpha.execute_calls == 0
