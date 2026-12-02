"""Security tests for M1 Features #1-#7: Exact-SQL HITL, RBAC, redaction, and fail-closed gates."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.auth import StaticAuthProvider
from backend.core import (
    AuthContext,
    ConnectionDescriptor,
    DeploymentMode,
    Dialect,
    RetrySettings,
    Settings,
    ValidationSettings,
)
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.model_engine import FakeModelAdapter
from backend.observability import InMemoryAuditSink, MetricsCollector
from backend.orchestration import (
    ConnectionRegistry,
    ExecutionApprovalStore,
    MetricsCatalogService,
    build_hybrid_pipeline,
)
from tests.conftest import LOCATIONS, NLP_LEXICON, SCHEMA_LEXICON, TODAY

pytestmark = pytest.mark.security

_SQL_A = (
    "SELECT d.name, SUM(s.total_amount - s.return_amount) AS net_sales "
    "FROM dealers d JOIN sales s ON s.dealer_id = d.dealer_id "
    "WHERE d.city = 'Trabzon' AND s.sale_date >= '2026-10-01' "
    "AND s.sale_date < '2026-11-01' AND s.status <> 'cancelled' "
    "GROUP BY d.name ORDER BY net_sales DESC LIMIT 5"
)
_SQL_B = "SELECT d.city, COUNT(*) AS cnt FROM dealers d GROUP BY d.city LIMIT 5"


def _make_second_db(path: Path) -> SQLiteAdapter:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, secret_note TEXT);
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            amount REAL NOT NULL
        );
        INSERT INTO customers VALUES (1, 'BETA_CUST_01', 'CONFIDENTIAL_BETA');
        INSERT INTO orders VALUES (10, 1, 5000.0);
        """
    )
    conn.commit()
    conn.close()
    return SQLiteAdapter(path)


def _build_sec_app(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
    *,
    responses: list[str] | None = None,
    mandatory_hitl: bool = False,
    clock: list[datetime] | None = None,
) -> tuple[TestClient, FakeModelAdapter, InMemoryAuditSink, dict[str, str], dict[str, AuthContext]]:
    beta_adapter = _make_second_db(tmp_path / "beta.sqlite")
    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-a",
            tenant_id="t-demo",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_ALPHA",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=True,
        ),
        lambda _d: adapter,
    )
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-b",
            tenant_id="t-beta",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_BETA",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=True,
        ),
        lambda _d: beta_adapter,
    )

    model = FakeModelAdapter(responses or [f"```sql\n{_SQL_A}\n```", f"```sql\n{_SQL_B}\n```"])
    audit = InMemoryAuditSink()
    metrics = MetricsCollector()
    pipeline = build_hybrid_pipeline(
        settings=Settings(
            retry=RetrySettings(max_attempts=3),
            validation=ValidationSettings(fail_closed_input_guard=True),
        ),
        database=adapter,
        model=model,
        knowledge=knowledge,
        nlp_lexicon=NLP_LEXICON,
        schema_lexicon=SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=audit,
        metrics=metrics,
        today=lambda: TODAY,
    )
    actors = {
        "admin": AuthContext(
            user_id="u-admin",
            tenant_id="t-demo",
            roles=frozenset({"admin"}),
            allowed_tables=frozenset({"dealers", "sales", "salaries"}),
            denied_columns=frozenset(),
            max_rows=1000,
        ),
        "analyst": AuthContext(
            user_id="u-analyst",
            tenant_id="t-demo",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers", "sales"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        ),
        "analyst2": AuthContext(
            user_id="u-analyst-2",
            tenant_id="t-demo",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers", "sales"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        ),
        "steward": AuthContext(
            user_id="u-steward",
            tenant_id="t-demo",
            roles=frozenset({"steward"}),
            allowed_tables=frozenset({"dealers", "sales"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=500,
        ),
        "operator": AuthContext(
            user_id="u-operator",
            tenant_id="t-demo",
            roles=frozenset({"operator"}),
            allowed_tables=frozenset({"dealers", "sales"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=500,
        ),
        "beta": AuthContext(
            user_id="u-beta",
            tenant_id="t-beta",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"customers", "orders"}),
            denied_columns=frozenset({"customers.secret_note"}),
            max_rows=100,
        ),
    }
    tokens = {f"tok-{k}": v for k, v in actors.items()}
    headers = {k: f"Bearer tok-{k}" for k in actors}
    now_box = clock or [datetime(2026, 12, 1, 12, 0, tzinfo=UTC)]
    app = create_app(
        pipeline,
        StaticAuthProvider(tokens),
        connection_owners={"conn-a": ("t-demo",), "conn-b": ("t-beta",)},
        connection_registry=registry,
        metrics=metrics,
        audit_sink=audit,
        knowledge=knowledge,
        deployment_mode=DeploymentMode.PRODUCTION if mandatory_hitl else DeploymentMode.DEVELOPMENT,
        fail_closed_ownership=True,
        mandatory_hitl=mandatory_hitl,
        now=lambda: now_box[0],
        approval_store=ExecutionApprovalStore(ttl_seconds=300),
    )
    return TestClient(app), model, audit, headers, actors


def test_m1_sec_exact_sql_hitl_zero_llm_regen_and_replay_blocked(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """UI-A03: Approved plan executes exact SQL A even if FakeModel would generate SQL B; replay 409."""
    client, model, _audit, hdrs, _ = _build_sec_app(
        tmp_path,
        adapter,
        knowledge,
        responses=[f"```sql\n{_SQL_A}\n```", f"```sql\n{_SQL_B}\n```"],
    )
    auth_h = {"Authorization": hdrs["analyst"]}

    plan = client.post(
        "/v2/plans",
        headers=auth_h,
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
        },
    ).json()
    assert plan["status"] == "preview_ready"
    assert "net_sales" in plan["sql_preview"]
    prompts_after_plan = len(model.prompts)
    assert prompts_after_plan == 1

    # Wrong user cannot approve
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/approve",
            headers={"Authorization": hdrs["analyst2"]},
            json={
                "expected_version": plan["version"],
                "expected_plan_hash": plan["plan_hash"],
                "expected_scope_hash": plan["scope_hash"],
            },
        ).status_code
        == 403
    )

    # Mismatched hash/version returns 409
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/approve",
            headers=auth_h,
            json={
                "expected_version": plan["version"],
                "expected_plan_hash": "0" * 64,
                "expected_scope_hash": plan["scope_hash"],
            },
        ).status_code
        == 409
    )

    app_data = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=auth_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()

    # Cross-tenant execute blocked 403
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/execute",
            headers={"Authorization": hdrs["beta"]},
            json={"approval_token": app_data["approval_token"]},
        ).status_code
        == 403
    )

    executed = client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=auth_h,
        json={"approval_token": app_data["approval_token"]},
    )
    assert executed.status_code == 200
    body = executed.json()
    assert body["status"] == "answered"
    assert "net_sales" in body["report"]["sql"]
    assert len(model.prompts) == prompts_after_plan

    # Single-use replay blocked 409
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/execute",
            headers=auth_h,
            json={"approval_token": app_data["approval_token"]},
        ).status_code
        == 409
    )


def test_m1_sec_mandatory_hitl_blocks_v1_query_and_hardens_commit_approved(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """UI-A03: mandatory_hitl=True blocks /v1/query; /v1/plan/commit & /v1/query/approved enforce L6."""
    client, model, _audit, hdrs, _ = _build_sec_app(
        tmp_path,
        adapter,
        knowledge,
        mandatory_hitl=True,
    )
    auth_h = {"Authorization": hdrs["analyst"]}

    assert (
        client.post(
            "/v1/query",
            headers=auth_h,
            json={"question": "Net satış nedir?", "connection_id": "conn-a"},
        ).status_code
        == 403
    )

    scope_hash = client.get("/v2/connections/conn-a/schema", headers=auth_h).json()["scope_hash"]

    # Forbidden table rejected at commit
    assert (
        client.post(
            "/v1/plan/commit",
            headers=auth_h,
            json={
                "connection_id": "conn-a",
                "scope_hash": scope_hash,
                "dialect": "sqlite",
                "sql": "SELECT amount FROM salaries",
            },
        ).status_code
        == 403
    )

    # Mismatched scope_hash rejected 409
    assert (
        client.post(
            "/v1/plan/commit",
            headers=auth_h,
            json={
                "connection_id": "conn-a",
                "scope_hash": "a" * 64,
                "dialect": "sqlite",
                "sql": "SELECT name FROM dealers",
            },
        ).status_code
        == 409
    )

    commit = client.post(
        "/v1/plan/commit",
        headers=auth_h,
        json={
            "connection_id": "conn-a",
            "scope_hash": scope_hash,
            "dialect": "sqlite",
            "sql": "SELECT name FROM dealers ORDER BY name LIMIT 3",
        },
    ).json()

    prompts_before = len(model.prompts)
    approved_exec = client.post(
        "/v1/query/approved",
        headers=auth_h,
        json={
            "token_id": commit["token_id"],
            "question": "Bayiler",
            "connection_id": "conn-a",
            "scope_hash": scope_hash,
            "expected_sql": "SELECT name FROM dealers ORDER BY name LIMIT 3",
        },
    )
    assert approved_exec.status_code == 200
    assert approved_exec.json()["status"] == "answered"
    assert len(model.prompts) == prompts_before


def test_m1_sec_metrics_health_and_feedback_hardening(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """UI-A06: /metrics & /v2/metrics admin-only; /ready/details null telemetry; /v1/feedback hardened."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)

    for endpoint in ("/metrics", "/v2/metrics"):
        assert client.get(endpoint).status_code == 401
        assert client.get(endpoint, headers={"Authorization": hdrs["analyst"]}).status_code == 403
        assert client.get(endpoint, headers={"Authorization": hdrs["admin"]}).status_code == 200

    # Unmeasured telemetry in default app without explicit database/queue probe stays null
    det = client.get("/ready/details", headers={"Authorization": hdrs["operator"]})
    assert det.status_code == 200
    det_body = det.json()
    assert det_body["queue_depth"] is None
    assert det_body["active_model_profile"] is None
    assert det_body["database_status"] is None

    # Feedback router Bearer auth + secret rejection + PII masking
    assert (
        client.post(
            "/v1/feedback", json={"request_id": "r1", "kind": "bug_report", "reason": "x"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/v1/feedback",
            headers={"Authorization": "Bearer wrong-tok"},
            json={"request_id": "r1", "kind": "bug_report", "reason": "x"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/v1/feedback",
            headers={"Authorization": hdrs["analyst"]},
            json={
                "request_id": "r1",
                "kind": "correction",
                "reason": "postgresql://admin:secret@host/db",
            },
        ).status_code
        == 403
    )
    ok_fb = client.post(
        "/v1/feedback",
        headers={"Authorization": hdrs["analyst"]},
        json={"request_id": "r1", "kind": "correction", "reason": "ali@example.com için düzeltme"},
    )
    assert ok_fb.status_code == 200
    assert "ali@example.com" not in ok_fb.text


def test_m1_sec_domain_v2_redaction_sod_policy_drift_and_gates(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Verify Schema, Knowledge SoD, Metrics, Runtime, Policy, Benchmark, Audit, History, Release."""
    clock = [datetime(2026, 12, 1, 12, 0, tzinfo=UTC)]
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge, clock=clock)
    analyst_h = {"Authorization": hdrs["analyst"]}
    steward_h = {"Authorization": hdrs["steward"]}
    admin_h = {"Authorization": hdrs["admin"]}
    operator_h = {"Authorization": hdrs["operator"]}

    # 1. Schema/Graph omits denied_tables & salaries & tax_number + ETag 304
    sch = client.get("/v2/connections/conn-a/schema", headers=analyst_h)
    assert sch.status_code == 200
    assert "salaries" not in sch.text.lower()
    assert "tax_number" not in sch.text.lower()
    etag = sch.headers["etag"]
    assert (
        client.get("/v2/connections/conn-a/schema", headers={**analyst_h, "If-None-Match": etag}).status_code
        == 304
    )

    graph = client.get("/v2/connections/conn-a/schema/graph", headers=analyst_h)
    assert graph.status_code == 200
    assert "denied_tables" not in graph.json()
    assert "salaries" not in graph.text.lower()
    assert client.get("/v2/connections/conn-b/schema", headers=analyst_h).status_code == 403

    # 2. Knowledge PII mask, SoD 403, draft->approve 409
    doc = client.post(
        "/v2/knowledge",
        headers=steward_h,
        json={"doc_id": "kb-sec-1", "title": "Kural", "source": "sozluk", "summary": "TC 12345678901"},
    ).json()
    assert doc["contains_raw_pii"] is False
    assert "12345678901" not in doc["summary"]
    assert (
        client.post(
            "/v2/knowledge/kb-sec-1/transition",
            headers=admin_h,
            json={"action": "approve", "expected_version": doc["version"]},
        ).status_code
        == 409
    )
    sub = client.post(
        "/v2/knowledge/kb-sec-1/transition",
        headers=steward_h,
        json={"action": "submit", "expected_version": doc["version"]},
    ).json()
    assert (
        client.post(
            "/v2/knowledge/kb-sec-1/transition",
            headers=steward_h,
            json={"action": "approve", "expected_version": sub["version"]},
        ).status_code
        == 403
    )

    # 3. Metrics catalog: draft activation 409, analyst 403, cycle 422, lineage redacted
    draft_m = client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "m_draft",
            "name": "taslak",
            "formula_text": "SUM(sales.total_amount)",
            "grain": ["dealer_id"],
            "lineage_sources": ["sales.total_amount", "salaries.amount", "dealers.tax_number"],
            "status": "draft",
        },
    ).json()
    assert "salaries.amount" not in draft_m["lineage_sources"]
    assert "dealers.tax_number" not in draft_m["lineage_sources"]
    assert (
        client.post(
            "/v2/metrics-catalog/m_draft/activate",
            headers=admin_h,
            json={"expected_version": draft_m["version"]},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/v2/metrics-catalog",
            headers=steward_h,
            json={"metric_id": "cyc", "name": "cyc", "formula_text": "cyc+1", "dependencies": ["cyc"]},
        ).status_code
        == 422
    )

    # 4. Security policy: float 1.5 -> 422, non-admin -> 403, stale -> 409, pending token invalidated
    assert (
        client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=analyst_h,
            json={"max_rows": 50},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=admin_h,
            json={"max_rows": 1.5},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=admin_h,
            json={"max_rows": True},
        ).status_code
        == 422
    )
    non_admin_pol = client.get("/v2/security/policies", headers=analyst_h).json()
    assert non_admin_pol["is_admin"] is False
    assert all(r["denied_columns"] == [] for r in non_admin_pol["roles"])

    plan = client.post(
        "/v2/plans",
        headers=analyst_h,
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
        },
    ).json()
    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    rev = client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    assert (
        client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=admin_h,
            json={"max_rows": 3, "expected_policy_revision": rev},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/execute",
            headers=analyst_h,
            json={"approval_token": app["approval_token"]},
        ).status_code
        == 409
    )

    # 5. Audit tenant override blocked & non-admin global metrics null
    assert client.get("/v2/audit?tenant_id=t-beta", headers=analyst_h).status_code == 403
    audit_a = client.get("/v2/audit", headers=analyst_h).json()
    assert audit_a["global_requests_total"] is None
    assert all(e["contains_raw_prompt"] is False for e in audit_a["events"])

    # 6. Runtime swap constraints & Benchmarks holdout/GPU gate & Release gates
    assert (
        client.post("/v2/runtime/swap", headers=analyst_h, json={"target_profile_id": "hati-q4"}).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/runtime/swap",
            headers=operator_h,
            json={"target_profile_id": "oversize-70b-fp16"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v2/benchmarks",
            headers=operator_h,
            json={"dataset_id": "birdturk-holdout", "profile_id": "hati-q4", "mode": "synthetic_dry_run"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/settings/release/rollback",
            headers=admin_h,
            json={"rollback_tag": "bad tag; rm -rf /"},
        ).status_code
        == 422
    )

    # 7. Dashboard drilldown denied column blocked & History TTL expiry
    dash = client.get("/v2/dashboard", headers=analyst_h).json()
    assert (
        client.post(
            "/v2/dashboard/drilldown",
            headers=analyst_h,
            json={"dashboard_id": dash["dashboard_id"], "widget_id": "w1", "level": "dealers.tax_number"},
        ).status_code
        == 403
    )
    clock[0] = clock[0] + timedelta(days=31)
    assert client.get("/v2/history", headers=analyst_h).json()["items"] == []


def test_m1_sec_sql_validate_idor_and_non_destruction_regression(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Challenger #1: Cross-owner/unknown base_plan_id -> 403; failed edit keeps base plan."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    analyst_h = {"Authorization": hdrs["analyst"]}
    steward_h = {"Authorization": hdrs["steward"]}
    beta_h = {"Authorization": hdrs["beta"]}

    plan = client.post(
        "/v2/plans",
        headers=analyst_h,
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
        },
    ).json()
    assert plan["status"] == "preview_ready"
    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()

    # 1. Cross-tenant IDOR attempt via base_plan_id -> 403
    assert (
        client.post(
            "/v2/sql/validate",
            headers=beta_h,
            json={
                "connection_id": "conn-b",
                "sql": "SELECT customer_id, name FROM customers LIMIT 5",
                "base_plan_id": plan["plan_id"],
            },
        ).status_code
        == 403
    )

    # 2. Same-tenant cross-user IDOR attempt via base_plan_id -> 403
    assert (
        client.post(
            "/v2/sql/validate",
            headers=steward_h,
            json={
                "connection_id": "conn-a",
                "sql": "SELECT dealer_id, name FROM dealers LIMIT 5",
                "base_plan_id": plan["plan_id"],
            },
        ).status_code
        == 403
    )

    # 3. Non-existent base_plan_id -> 403 (no oracle, no 500); whitespace -> 422
    assert (
        client.post(
            "/v2/sql/validate",
            headers=analyst_h,
            json={
                "connection_id": "conn-a",
                "sql": "SELECT dealer_id, name FROM dealers LIMIT 5",
                "base_plan_id": "plan-does-not-exist",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/sql/validate",
            headers=analyst_h,
            json={
                "connection_id": "conn-a",
                "sql": "SELECT dealer_id, name FROM dealers LIMIT 5",
                "base_plan_id": "   ",
            },
        ).status_code
        == 422
    )

    # 4. Failed/rejected edit by owner must NOT invalidate existing approved plan
    assert (
        client.post(
            "/v2/sql/validate",
            headers=analyst_h,
            json={
                "connection_id": "conn-a",
                "sql": "SELECT amount FROM salaries",
                "base_plan_id": plan["plan_id"],
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/sql/validate",
            headers=analyst_h,
            json={
                "connection_id": "conn-a",
                "sql": "SELECT FROM",
                "base_plan_id": plan["plan_id"],
            },
        ).status_code
        == 422
    )

    # Original owner's approved plan still executes cleanly
    exec_resp = client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": app["approval_token"]},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "answered"


def test_m1_sec_template_bypass_hitl_parity(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Template-bypass branch in create_plan enforces RBAC, zero-execution preview, and HITL binding."""
    client, model, _audit, hdrs, _ = _build_sec_app(
        tmp_path,
        adapter,
        knowledge,
        responses=["```sql\nSELECT 999\n```"],
    )
    analyst_h = {"Authorization": hdrs["analyst"]}

    plan = client.post(
        "/v2/plans",
        headers=analyst_h,
        json={"question": "Net satış tutarı nedir?", "connection_id": "conn-a"},
    ).json()
    assert plan["status"] == "preview_ready"
    assert model.prompts == []
    assert "total_amount" in plan["sql_preview"].lower()

    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    exec_resp = client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": app["approval_token"]},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "answered"
    assert model.prompts == []


def test_m1_sec_knowledge_source_doc_id_and_history_pii_screening(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Challenger #2 + History: Screen KB source/doc_id for secrets/PII and mask history questions."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    steward_h = {"Authorization": hdrs["steward"]}
    analyst_h = {"Authorization": hdrs["analyst"]}

    for bad_payload in (
        {
            "doc_id": "kb-bad-pg",
            "title": "Kural",
            "source": "postgresql://admin:hunter2@prod-db/main",
            "summary": "Açıklama",
        },
        {
            "doc_id": "kb-bad-mysql",
            "title": "Kural",
            "source": "mysql://u:p@host/db",
            "summary": "Açıklama",
        },
        {
            "doc_id": "kb-bad-apikey",
            "title": "Kural",
            "source": "api_key=supersecret123",
            "summary": "Açıklama",
        },
        {
            "doc_id": "kb-bad-bearer",
            "title": "Kural",
            "source": "Bearer secret-tok",
            "summary": "Açıklama",
        },
        {
            "doc_id": "sk-secret1234567890",
            "title": "Kural",
            "source": "kurumsal-sozluk",
            "summary": "Açıklama",
        },
        {
            "doc_id": "12345678901",
            "title": "Kural",
            "source": "kurumsal-sozluk",
            "summary": "Açıklama",
        },
    ):
        assert client.post("/v2/knowledge", headers=steward_h, json=bad_payload).status_code == 403

    # Benign https URL without credentials succeeds
    benign = client.post(
        "/v2/knowledge",
        headers=steward_h,
        json={
            "doc_id": "kb-benign-url",
            "title": "Dokümantasyon",
            "source": "https://docs.kurum.example/sql-rehberi",
            "summary": "Kurumsal SQL rehberi",
        },
    )
    assert benign.status_code == 201

    # PII in source is masked in POST and GET
    pii_doc = client.post(
        "/v2/knowledge",
        headers=steward_h,
        json={
            "doc_id": "kb-pii-src",
            "title": "İletişim Kuralı",
            "source": "ali@example.com / 12345678901",
            "summary": "Dahili kaynak",
        },
    )
    assert pii_doc.status_code == 201
    assert "ali@example.com" not in pii_doc.text
    assert "12345678901" not in pii_doc.text
    assert "[EMAIL]" in pii_doc.json()["source"]
    assert "[TCKN]" in pii_doc.json()["source"]

    kb_list = client.get("/v2/knowledge", headers=analyst_h)
    assert kb_list.status_code == 200
    assert "hunter2" not in kb_list.text
    assert "supersecret123" not in kb_list.text
    assert "ali@example.com" not in kb_list.text
    assert "12345678901" not in kb_list.text

    # History PII masking
    plan = client.post(
        "/v2/plans",
        headers=analyst_h,
        json={
            "question": "12345678901 ve ali@example.com için Net satış tutarı nedir?",
            "connection_id": "conn-a",
        },
    ).json()
    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    assert (
        client.post(
            f"/v2/plans/{plan['plan_id']}/execute",
            headers=analyst_h,
            json={"approval_token": app["approval_token"]},
        ).status_code
        == 200
    )
    hist = client.get("/v2/history", headers=analyst_h)
    assert hist.status_code == 200
    assert "12345678901" not in hist.text
    assert "ali@example.com" not in hist.text
    assert any(
        "[TCKN]" in item["question"] and "[EMAIL]" in item["question"] for item in hist.json()["items"]
    )


def test_m1_sec_dashboard_multi_user_and_metrics_rbac_sod_secret_hardening(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Dashboard allows multiple users in same tenant; Metrics enforces approver-only, SoD, and secret/PII."""
    client, _model, _audit, hdrs, actors = _build_sec_app(tmp_path, adapter, knowledge)
    analyst_h = {"Authorization": hdrs["analyst"]}
    analyst2_h = {"Authorization": hdrs["analyst2"]}
    steward_h = {"Authorization": hdrs["steward"]}
    admin_h = {"Authorization": hdrs["admin"]}

    # Multi-user dashboard in same tenant
    d1 = client.get("/v2/dashboard", headers=analyst_h)
    d2 = client.get("/v2/dashboard", headers=analyst2_h)
    assert d1.status_code == 200
    assert d2.status_code == 200
    assert d1.json()["dashboard_id"] != d2.json()["dashboard_id"]

    # Analyst cannot create pre-approved metric
    assert (
        client.post(
            "/v2/metrics-catalog",
            headers=analyst_h,
            json={
                "metric_id": "m_analyst_approved",
                "name": "yetkisiz onay",
                "formula_text": "SUM(sales.total_amount)",
                "status": "approved",
            },
        ).status_code
        == 403
    )

    # Steward creates approved metric, cannot self-activate (SoD 403); admin activates (200)
    created = client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "m_sod_metric",
            "name": "Gelir ali@example.com",
            "formula_text": "SUM(sales.total_amount)",
            "grain": ["dealer_id", "12345678901"],
            "lineage_sources": ["sales.total_amount"],
            "status": "approved",
        },
    )
    assert created.status_code == 201
    m_body = created.json()
    assert "ali@example.com" not in m_body["name"]
    assert "12345678901" not in str(m_body["grain"])
    assert m_body["formula_text"] == "SUM(sales.total_amount)"

    assert (
        client.post(
            "/v2/metrics-catalog/m_sod_metric/activate",
            headers=steward_h,
            json={"expected_version": m_body["version"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/metrics-catalog/m_sod_metric/activate",
            headers=admin_h,
            json={"expected_version": m_body["version"]},
        ).status_code
        == 200
    )

    # Secret markers in metrics-catalog rejected 403
    for bad_m in (
        {"metric_id": "m_sec_1", "name": "api_key=secret123", "formula_text": "SUM(sales.total_amount)"},
        {
            "metric_id": "m_sec_2",
            "name": "bad",
            "formula_text": "postgresql://admin:hunter2@db/main",
        },
        {"metric_id": "sk-secret1234567890", "name": "bad", "formula_text": "SUM(sales.total_amount)"},
    ):
        assert client.post("/v2/metrics-catalog", headers=steward_h, json=bad_m).status_code == 403

    # Dotless lineage fail-closed when scoped is None
    svc = MetricsCatalogService()
    created_dotless = svc.create_metric(
        actors["steward"],
        metric_id="m_dotless",
        name="noktasız",
        formula_text="SUM(sales.total_amount)",
        grain=("sales",),
        lineage_sources=("salaries", "tax_number", "sales"),
        status="draft",
    )
    assert "salaries" not in created_dotless.lineage_sources
    assert "tax_number" not in created_dotless.lineage_sources
    assert "sales" in created_dotless.lineage_sources


def test_m1_sec_concurrent_execute_plan_single_winner_and_consumed_status(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Concurrent execute_plan calls yield one 200 winner and keep consumed status."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    analyst_h = {"Authorization": hdrs["analyst"]}

    plan = client.post(
        "/v2/plans",
        headers=analyst_h,
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
        },
    ).json()
    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()

    def _fire() -> int:
        return client.post(
            f"/v2/plans/{plan['plan_id']}/execute",
            headers=analyst_h,
            json={"approval_token": app["approval_token"]},
        ).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(lambda _: _fire(), range(6)))

    assert statuses.count(200) == 1
    assert statuses.count(409) == 5
    # Verify plan status remained consumed (replay still returns 409)
    assert _fire() == 409


def test_m1_sec_exports_cross_user_rbac_and_unconditional_policy_drift_blocked(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Challenger #1: /v2/exports rejects cross-user reports & stale policy unconditionally."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    admin_h = {"Authorization": hdrs["admin"]}
    analyst_h = {"Authorization": hdrs["analyst"]}
    analyst2_h = {"Authorization": hdrs["analyst2"]}

    # 1. Admin executes a salaries query (forbidden to analyst)
    sal_plan = client.post(
        "/v2/sql/validate",
        headers=admin_h,
        json={"connection_id": "conn-a", "sql": "SELECT employee_id, amount FROM salaries LIMIT 5"},
    ).json()
    assert sal_plan["status"] == "preview_ready"
    sal_app = client.post(
        f"/v2/plans/{sal_plan['plan_id']}/approve",
        headers=admin_h,
        json={
            "expected_version": sal_plan["version"],
            "expected_plan_hash": sal_plan["plan_hash"],
            "expected_scope_hash": sal_plan["scope_hash"],
        },
    ).json()
    sal_exec = client.post(
        f"/v2/plans/{sal_plan['plan_id']}/execute",
        headers=admin_h,
        json={"approval_token": sal_app["approval_token"]},
    ).json()
    sal_report_ref = str(sal_exec["request_id"])

    # Analyst cannot export admin's salaries report (403)
    for fmt in ("csv", "xlsx", "pdf"):
        assert (
            client.post(
                "/v2/exports",
                headers=analyst_h,
                json={"report_ref": sal_report_ref, "format": fmt},
            ).status_code
            == 403
        )

    # 2. Analyst executes own dealers report
    dlr_plan = client.post(
        "/v2/sql/validate",
        headers=analyst_h,
        json={"connection_id": "conn-a", "sql": "SELECT dealer_id, name FROM dealers LIMIT 5"},
    ).json()
    dlr_app = client.post(
        f"/v2/plans/{dlr_plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": dlr_plan["version"],
            "expected_plan_hash": dlr_plan["plan_hash"],
            "expected_scope_hash": dlr_plan["scope_hash"],
        },
    ).json()
    dlr_exec = client.post(
        f"/v2/plans/{dlr_plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": dlr_app["approval_token"]},
    ).json()
    dlr_report_ref = str(dlr_exec["request_id"])

    # Same-tenant peer with identical permissions cannot export analyst's report (403)
    assert (
        client.post(
            "/v2/exports",
            headers=analyst2_h,
            json={"report_ref": dlr_report_ref, "format": "csv"},
        ).status_code
        == 403
    )

    # Owner can export before policy change (201)
    ok_exp = client.post(
        "/v2/exports",
        headers=analyst_h,
        json={"report_ref": dlr_report_ref, "format": "csv"},
    )
    assert ok_exp.status_code == 201
    old_policy_hash = ok_exp.json()["policy_hash"]

    # 3. Admin changes analyst role max_rows -> policy_hash drifts
    rev = client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    assert (
        client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=admin_h,
            json={"max_rows": 2, "expected_policy_revision": rev},
        ).status_code
        == 200
    )

    # Omitting expected_policy_hash STILL rejects stale report (403)
    assert (
        client.post(
            "/v2/exports",
            headers=analyst_h,
            json={"report_ref": dlr_report_ref, "format": "csv"},
        ).status_code
        == 403
    )
    # Providing stale expected_policy_hash returns 409
    assert (
        client.post(
            "/v2/exports",
            headers=analyst_h,
            json={
                "report_ref": dlr_report_ref,
                "format": "csv",
                "expected_policy_hash": old_policy_hash,
            },
        ).status_code
        == 409
    )


def test_m1_sec_metrics_formula_non_numeric_pii_rejected_numeric_literals_preserved(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Challenger #2: Non-numeric PII/tokens in formula_text rejected 403; numeric SQL literals intact."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    steward_h = {"Authorization": hdrs["steward"]}

    bad_formulas = (
        ("m_pii_email", "SUM(sales.total_amount) /* pii: veli@corp.local */"),
        ("m_pii_phone_intl", "SUM(sales.total_amount) /* +90 532 123 45 67 */"),
        ("m_pii_phone_local", "SUM(sales.total_amount) /* 05321234567 */"),
        ("m_pii_iban", "SUM(sales.total_amount) /* TR330006100519786457841326 */"),
        (
            "m_pii_jwt",
            "SUM(sales.total_amount) /* "
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig */",
        ),
        ("m_pii_bearer_tab", "SUM(sales.total_amount) /* bearer\tmy_tab_token */"),
    )
    for mid, formula in bad_formulas:
        resp = client.post(
            "/v2/metrics-catalog",
            headers=steward_h,
            json={
                "metric_id": mid,
                "name": "güvenlik testi",
                "formula_text": formula,
                "grain": ["dealer_id"],
                "lineage_sources": ["sales.total_amount"],
                "status": "draft",
            },
        )
        assert resp.status_code == 403, f"Expected 403 for {mid}, got {resp.status_code}"

    # Tab-separated bearer also rejected 403 in /v2/knowledge
    assert (
        client.post(
            "/v2/knowledge",
            headers=steward_h,
            json={
                "doc_id": "kb-tab-bearer",
                "title": "Test",
                "source": "bearer\tmy_tab_token",
                "summary": "Özet",
            },
        ).status_code
        == 403
    )

    # Legitimate 11-digit and 10-digit numeric SQL literals remain completely intact
    numeric_formula = "CASE WHEN sales.total_amount > 12345678901 THEN 5000000000 ELSE 0 END"
    ok_metric = client.post(
        "/v2/metrics-catalog",
        headers=steward_h,
        json={
            "metric_id": "m_numeric_literal",
            "name": "büyük tutar eşiği",
            "formula_text": numeric_formula,
            "grain": ["dealer_id"],
            "lineage_sources": ["sales.total_amount"],
            "status": "draft",
        },
    )
    assert ok_metric.status_code == 201
    assert ok_metric.json()["formula_text"] == numeric_formula


def test_m1_sec_dashboard_explicit_id_squatting_and_cross_user_isolation(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Dashboard blocks explicit ID squatting (pre- and post-creation) and cross-user drilldown/widgets."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    analyst_h = {"Authorization": hdrs["analyst"]}
    analyst2_h = {"Authorization": hdrs["analyst2"]}
    beta_h = {"Authorization": hdrs["beta"]}

    # 1. Pre-creation squatting: analyst & beta cannot pre-claim analyst2's default dashboard ID
    target_default_id = "dash-t-demo-u-analyst-2"
    assert client.get(f"/v2/dashboard?dashboard_id={target_default_id}", headers=analyst_h).status_code == 403
    assert client.get(f"/v2/dashboard?dashboard_id={target_default_id}", headers=beta_h).status_code == 403
    assert (
        client.get(f"/v2/dashboard?dashboard_id={target_default_id.upper()}", headers=analyst_h).status_code
        == 403
    )

    # analyst2's own default GET /v2/dashboard still succeeds cleanly (no squatting DoS)
    d2 = client.get("/v2/dashboard", headers=analyst2_h)
    assert d2.status_code == 200
    assert d2.json()["dashboard_id"] == target_default_id

    # 2. Post-creation cross-user read/overwrite & custom ID isolation
    assert client.get(f"/v2/dashboard?dashboard_id={target_default_id}", headers=analyst_h).status_code == 403
    custom_a = client.get("/v2/dashboard?dashboard_id=custom-ops-a", headers=analyst_h)
    assert custom_a.status_code == 200
    assert client.get("/v2/dashboard?dashboard_id=custom-ops-a", headers=analyst2_h).status_code == 403

    # 3. Cross-user drilldown on another user's dashboard_id blocked 403
    assert (
        client.post(
            "/v2/dashboard/drilldown",
            headers=analyst_h,
            json={"dashboard_id": target_default_id, "widget_id": "w1", "level": "dealers.city"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v2/dashboard/drilldown",
            headers=analyst2_h,
            json={"dashboard_id": "custom-ops-a", "widget_id": "w1", "level": "dealers.city"},
        ).status_code
        == 403
    )

    # 4. Same-role user isolation: analyst's executed query widget must not leak into analyst2's dashboard
    plan = client.post(
        "/v2/sql/validate",
        headers=analyst_h,
        json={"connection_id": "conn-a", "sql": "SELECT name, city FROM dealers LIMIT 2"},
    ).json()
    app = client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    exec_resp = client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": app["approval_token"]},
    )
    assert exec_resp.status_code == 200
    req_prefix = str(exec_resp.json()["request_id"])[:8]

    d1 = client.get("/v2/dashboard", headers=analyst_h).json()
    d2_after = client.get("/v2/dashboard", headers=analyst2_h).json()
    assert any(w["widget_id"] == f"w-{req_prefix}" for w in d1["widgets"])
    assert not any(w["widget_id"] == f"w-{req_prefix}" for w in d2_after["widgets"])


def test_m1_sec_benign_sk_substrings_accepted_and_real_sk_tokens_rejected(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    """Benign 'sk-' substrings (task-1, risk-adjusted) return 201; real sk-... tokens return 403."""
    client, _model, _audit, hdrs, _ = _build_sec_app(tmp_path, adapter, knowledge)
    steward_h = {"Authorization": hdrs["steward"]}

    # Benign metrics-catalog identifiers & descriptions containing 'sk-' substring succeed (201)
    for mid, mname, formula in (
        ("task-1", "Task 1 Oranı", "COUNT(DISTINCT dealers.dealer_id)"),
        ("risk-adjusted", "Risk-Adjusted Score", "SUM(sales.total_amount) * 0.95"),
        ("risk-score", "desk-1 Risk Skoru", "SUM(sales.total_amount - sales.return_amount)"),
    ):
        resp = client.post(
            "/v2/metrics-catalog",
            headers=steward_h,
            json={
                "metric_id": mid,
                "name": mname,
                "formula_text": formula,
                "grain": ["dealers"],
                "lineage_sources": ["sales.total_amount"],
                "status": "draft",
            },
        )
        assert resp.status_code == 201, f"Expected 201 for {mid}, got {resp.status_code}: {resp.text}"

    # Real sk- prefixed tokens in metrics-catalog remain rejected (403)
    for bad_mid, bad_formula in (
        ("sk-secret1234567890", "SUM(sales.total_amount)"),
        ("m-bad-sk-formula", "SUM(sales.total_amount) /* sk-live-1234567890abcdef */"),
        ("m-bad-sk-upper", "SUM(sales.total_amount) /* SK-PROJ1234567890 */"),
    ):
        bad_resp = client.post(
            "/v2/metrics-catalog",
            headers=steward_h,
            json={
                "metric_id": bad_mid,
                "name": "token test",
                "formula_text": bad_formula,
                "grain": ["dealers"],
                "lineage_sources": ["sales.total_amount"],
                "status": "draft",
            },
        )
        assert bad_resp.status_code == 403, f"Expected 403 for {bad_mid}, got {bad_resp.status_code}"

    # Benign knowledge entries containing 'sk-' substring succeed (201)
    for doc_id, title, summary in (
        ("task-1", "Risk-Adjusted Revenue", "task-1 risk-score açıklaması"),
        ("desk-1", "Desk-1 Satış Tanımı", "risk-adjusted gelir kuralı"),
    ):
        kb_ok = client.post(
            "/v2/knowledge",
            headers=steward_h,
            json={
                "doc_id": doc_id,
                "title": title,
                "source": "kurumsal-sozluk",
                "summary": summary,
            },
        )
        assert kb_ok.status_code == 201, f"Expected 201 for {doc_id}, got {kb_ok.status_code}: {kb_ok.text}"

    # Real sk- prefixed tokens in knowledge remain rejected (403)
    for bad_kb in (
        {
            "doc_id": "sk-secret1234567890",
            "title": "Bad ID",
            "source": "kurumsal-sozluk",
            "summary": "Özet",
        },
        {
            "doc_id": "kb-bad-sk-summary",
            "title": "Bad Summary",
            "source": "kurumsal-sozluk",
            "summary": "Anahtar: sk-live-1234567890abcdef",
        },
        {
            "doc_id": "kb-bad-sk-upper",
            "title": "SK-SECRET1234567890",
            "source": "kurumsal-sozluk",
            "summary": "Özet",
        },
    ):
        kb_bad = client.post("/v2/knowledge", headers=steward_h, json=bad_kb)
        assert kb_bad.status_code == 403, f"Expected 403 for {bad_kb['doc_id']}, got {kb_bad.status_code}"
