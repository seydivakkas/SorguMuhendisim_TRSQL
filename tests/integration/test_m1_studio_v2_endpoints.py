"""Integration tests for M1 Studio V2 endpoints: Auth/Me, Connections, SQL Explain/Validate, Turns."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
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
)
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.model_engine import FakeModelAdapter
from backend.observability import InMemoryAuditSink, MetricsCollector
from backend.orchestration import ConnectionRegistry, build_hybrid_pipeline
from tests.conftest import LOCATIONS, NLP_LEXICON, SCHEMA_LEXICON, TODAY

pytestmark = pytest.mark.integration


def _create_beta_sqlite(path: Path) -> SQLiteAdapter:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        INSERT INTO customers VALUES (1, 'BETA_UNIQUE_CUSTOMER');
        """
    )
    conn.commit()
    conn.close()
    return SQLiteAdapter(path)


def test_m1_int_auth_me_multi_connection_explain_validate_and_turns(
    tmp_path: Path,
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
) -> None:
    beta_adapter = _create_beta_sqlite(tmp_path / "beta_int.sqlite")
    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-a",
            tenant_id="t-demo",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_A",  # noqa: S106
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
            secret_ref="env:TRSQL_B",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=True,
        ),
        lambda _d: beta_adapter,
    )

    model = FakeModelAdapter(
        [
            "```sql\n"
            "SELECT d.name, SUM(s.total_amount - s.return_amount) AS net_sales "
            "FROM dealers d JOIN sales s ON s.dealer_id = d.dealer_id "
            "WHERE d.city = 'Trabzon' AND s.sale_date >= '2026-10-01' "
            "AND s.sale_date < '2026-11-01' AND s.status <> 'cancelled' "
            "GROUP BY d.name ORDER BY net_sales DESC LIMIT 5\n"
            "```"
        ]
    )
    audit = InMemoryAuditSink()
    pipeline = build_hybrid_pipeline(
        settings=Settings(retry=RetrySettings(max_attempts=3)),
        database=adapter,
        model=model,
        knowledge=knowledge,
        nlp_lexicon=NLP_LEXICON,
        schema_lexicon=SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=audit,
        metrics=MetricsCollector(),
        today=lambda: TODAY,
    )

    actors = {
        "viewer": AuthContext(
            user_id="u-v",
            tenant_id="t-demo",
            roles=frozenset({"viewer"}),
            allowed_tables=frozenset({"dealers"}),
            max_rows=50,
        ),
        "analyst": AuthContext(
            user_id="u-a",
            tenant_id="t-demo",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers", "sales"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        ),
        "admin": AuthContext(
            user_id="u-adm",
            tenant_id="t-demo",
            roles=frozenset({"admin"}),
            allowed_tables=frozenset({"dealers", "sales", "salaries"}),
            max_rows=1000,
        ),
        "beta": AuthContext(
            user_id="u-b",
            tenant_id="t-beta",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"customers"}),
            max_rows=100,
        ),
    }
    app = create_app(
        pipeline,
        StaticAuthProvider({f"tok-{k}": v for k, v in actors.items()}),
        connection_owners={"conn-a": ("t-demo",), "conn-b": ("t-beta",)},
        connection_registry=registry,
        audit_sink=audit,
        deployment_mode=DeploymentMode.DEVELOPMENT,
        fail_closed_ownership=True,
        now=lambda: datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
    )
    client = TestClient(app)

    # 1. /v2/auth/me capabilities differ deterministically across roles
    me_viewer = client.get("/v2/auth/me", headers={"Authorization": "Bearer tok-viewer"}).json()
    me_admin = client.get("/v2/auth/me", headers={"Authorization": "Bearer tok-admin"}).json()
    assert "query:execute" not in me_viewer["capabilities"]
    assert "connections:manage" in me_admin["capabilities"]

    # 2. Multi-connection selection & zero fallback on unknown connection
    assert (
        client.post(
            "/v2/connections/conn-missing/select", headers={"Authorization": "Bearer tok-analyst"}
        ).status_code
        == 403
    )
    sel_b = client.post("/v2/connections/conn-b/select", headers={"Authorization": "Bearer tok-beta"})
    assert sel_b.status_code == 200
    assert sel_b.json()["active_connection_id"] == "conn-b"

    # 3. /v2/sql/explain runs EXPLAIN QUERY PLAN only and rejects EXPLAIN ANALYZE / DDL
    exp_ok = client.post(
        "/v2/sql/explain",
        headers={"Authorization": "Bearer tok-analyst"},
        json={"connection_id": "conn-a", "sql": "SELECT name FROM dealers LIMIT 5"},
    )
    assert exp_ok.status_code == 200
    assert exp_ok.json()["is_read_only"] is True
    assert len(exp_ok.json()["explain_plan_text"]) > 0

    for bad_sql in ("EXPLAIN ANALYZE SELECT name FROM dealers", "DROP TABLE dealers", "SELECT 1; SELECT 2"):
        assert client.post(
            "/v2/sql/explain",
            headers={"Authorization": "Bearer tok-analyst"},
            json={"connection_id": "conn-a", "sql": bad_sql},
        ).status_code in (403, 422)

    # 4. /v2/sql/validate creates new HITL plan and invalidates base plan approval token
    base_plan = client.post(
        "/v2/plans",
        headers={"Authorization": "Bearer tok-analyst"},
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
        },
    ).json()
    assert base_plan["status"] == "preview_ready"
    base_app_resp = client.post(
        f"/v2/plans/{base_plan['plan_id']}/approve",
        headers={"Authorization": "Bearer tok-analyst"},
        json={
            "expected_version": base_plan["version"],
            "expected_plan_hash": base_plan["plan_hash"],
            "expected_scope_hash": base_plan["scope_hash"],
        },
    )
    assert base_app_resp.status_code == 200
    base_app = base_app_resp.json()
    assert "approval_token" in base_app

    edited = client.post(
        "/v2/sql/validate",
        headers={"Authorization": "Bearer tok-analyst"},
        json={
            "connection_id": "conn-a",
            "sql": "SELECT dealer_id, name FROM dealers LIMIT 2",
            "base_plan_id": base_plan["plan_id"],
        },
    )
    assert edited.status_code == 200
    assert edited.json()["status"] == "preview_ready"
    assert (
        client.post(
            f"/v2/plans/{base_plan['plan_id']}/execute",
            headers={"Authorization": "Bearer tok-analyst"},
            json={"approval_token": base_app["approval_token"]},
        ).status_code
        == 409
    )

    # 5. Session turns enforce CAS expected_revision
    t1 = client.post(
        "/v2/sessions/sess-int-1/turns",
        headers={"Authorization": "Bearer tok-analyst"},
        json={
            "question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?",
            "connection_id": "conn-a",
            "expected_revision": 0,
        },
    )
    assert t1.status_code == 200
    assert t1.json()["revision"] == 1
    assert (
        client.post(
            "/v2/sessions/sess-int-1/turns",
            headers={"Authorization": "Bearer tok-analyst"},
            json={"question": "Rize", "connection_id": "conn-a", "expected_revision": 0},
        ).status_code
        == 409
    )
