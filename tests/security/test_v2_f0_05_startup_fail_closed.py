"""Security tests for V2/F0.05 — Production fail-closed startup and ownership enforcement."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.api import (
    create_app,
    create_default_app,
    evaluate_startup_check,
    parse_connection_owners_env,
)
from backend.auth import StaticAuthProvider
from backend.core.config import DeploymentMode, RetrySettings, Settings
from backend.core.contracts import AuthContext
from backend.core.errors import ConfigError
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.model_engine import FakeModelAdapter
from backend.observability import InMemoryAuditSink
from backend.orchestration import build_hybrid_pipeline
from tests.conftest import LOCATIONS, NLP_LEXICON, SCHEMA_LEXICON, TODAY


@pytest.mark.security
def test_v2_f0_05_full_synthetic_production_startup_check_and_owned_requests(
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    """V2-T-F0.05-01: Full synthetic security configuration is ready and serves owned requests."""
    owners = parse_connection_owners_env('{"demo": ["t-demo"]}')
    assert owners == {"demo": ("t-demo",)}

    check = evaluate_startup_check(
        deployment_mode=DeploymentMode.PRODUCTION,
        ownership_configured=True,
        policies_configured=True,
        auth_configured=True,
        db_role_configured=True,
        connection_registry_configured=True,
    )
    assert check.ready is True
    assert check.missing_checks == ()

    pipeline = build_hybrid_pipeline(
        settings=Settings(retry=RetrySettings(max_attempts=3)),
        database=adapter,
        model=FakeModelAdapter(["```sql\nSELECT COUNT(*) FROM dealers\n```"]),
        knowledge=knowledge,
        nlp_lexicon=NLP_LEXICON,
        schema_lexicon=SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=InMemoryAuditSink(),
        today=lambda: TODAY,
    )
    app = create_app(
        pipeline,
        StaticAuthProvider({"tok": analyst}),
        connection_owners=owners,
        deployment_mode=DeploymentMode.PRODUCTION,
    )
    client = TestClient(app)

    plan_resp = client.post(
        "/v1/plan",
        json={"question": "Kaç bayi var?", "connection_id": "demo"},
        headers={"Authorization": "Bearer tok"},
    )
    assert plan_resp.status_code == 200

    query_resp = client.post(
        "/v1/query",
        json={"question": "Kaç bayi var?", "connection_id": "demo"},
        headers={"Authorization": "Bearer tok"},
    )
    assert query_resp.status_code == 200


@pytest.mark.security
def test_v2_f0_05_missing_ownership_rejects_query_plan_and_blocks_production_boot(
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
    db_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """V2-T-F0.05-02: Missing ownership rejects /v1/query, /v1/plan, and production readiness."""
    incomplete = evaluate_startup_check(
        deployment_mode=DeploymentMode.PRODUCTION,
        ownership_configured=False,
        policies_configured=True,
        auth_configured=True,
        db_role_configured=True,
        connection_registry_configured=True,
    )
    assert incomplete.ready is False
    assert "ownership" in incomplete.missing_checks

    pipeline = build_hybrid_pipeline(
        settings=Settings(retry=RetrySettings(max_attempts=3)),
        database=adapter,
        model=FakeModelAdapter(["```sql\nSELECT COUNT(*) FROM dealers\n```"]),
        knowledge=knowledge,
        nlp_lexicon=NLP_LEXICON,
        schema_lexicon=SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=InMemoryAuditSink(),
        today=lambda: TODAY,
    )
    # No connection_owners passed in production mode -> fail closed 403 on both /v1/plan and /v1/query
    app = create_app(
        pipeline,
        StaticAuthProvider({"tok": analyst}),
        connection_owners=None,
        deployment_mode=DeploymentMode.PRODUCTION,
    )
    client = TestClient(app)

    plan_resp = client.post(
        "/v1/plan",
        json={"question": "Kaç bayi var?", "connection_id": "demo"},
        headers={"Authorization": "Bearer tok"},
    )
    assert plan_resp.status_code == 403

    query_resp = client.post(
        "/v1/query",
        json={"question": "Kaç bayi var?", "connection_id": "demo"},
        headers={"Authorization": "Bearer tok"},
    )
    assert query_resp.status_code == 403

    # create_default_app without TRSQL_ENV (defaults to production) fails closed
    policies_dir = tmp_path / "policies"
    policies_dir.mkdir()
    (policies_dir / "analyst.toml").write_text(
        'role = "analyst"\nallowed_tables = ["dealers"]\nmax_rows = 100\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("TRSQL_ENV", raising=False)
    monkeypatch.delenv("TRSQL_DEPLOYMENT_MODE", raising=False)
    monkeypatch.delenv("TRSQL_CONNECTION_OWNERS", raising=False)
    monkeypatch.delenv("TRSQL_OIDC_JWKS", raising=False)
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(db_path))
    monkeypatch.setenv("TRSQL_POLICIES_DIR", str(policies_dir))

    with pytest.raises(ConfigError):
        create_default_app()
