"""Security tests for V2/F0.05 — Production fail-closed startup and ownership enforcement."""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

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


def _b64uint(val: int) -> str:
    raw = val.to_bytes((val.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


@pytest.mark.security
def test_v2_f0_05_production_default_app_oidc_and_mandatory_hitl_fail_closed(
    db_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production create_default_app rejects TRSQL_MANDATORY_HITL=false and enforces HITL + OIDC."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = priv.public_key().public_numbers()
    jwk: dict[str, Any] = {
        "kty": "RSA",
        "kid": "prod-k1",
        "use": "sig",
        "alg": "RS256",
        "n": _b64uint(pub.n),
        "e": _b64uint(pub.e),
    }
    jwks_path = tmp_path / "jwks.json"
    jwks_path.write_text(json.dumps({"keys": [jwk]}), encoding="utf-8")

    policies_dir = tmp_path / "policies"
    policies_dir.mkdir()
    (policies_dir / "analyst.toml").write_text(
        'role = "analyst"\nallowed_tables = ["dealers", "sales"]\nmax_rows = 100\n',
        encoding="utf-8",
    )

    monkeypatch.delenv("TRSQL_ENV", raising=False)
    monkeypatch.setenv("TRSQL_DEPLOYMENT_MODE", "production")
    monkeypatch.setenv("TRSQL_OIDC_JWKS", str(jwks_path))
    monkeypatch.setenv("TRSQL_OIDC_ISSUER", "https://idp.example.local/realms/trsql")
    monkeypatch.setenv("TRSQL_OIDC_AUDIENCE", "trsql-api")
    monkeypatch.setenv("TRSQL_CONNECTION_OWNERS", '{"default": ["t-demo"]}')
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(db_path))
    monkeypatch.setenv("TRSQL_DB_ROLE", "trsql_ro")
    monkeypatch.setenv("TRSQL_POLICIES_DIR", str(policies_dir))
    monkeypatch.setenv("TRSQL_MODEL_PATH", str(tmp_path / "unused-model.gguf"))
    monkeypatch.setenv("TRSQL_EMBEDDING_MODEL_PATH", str(tmp_path / "unused-emb"))

    prod_cfg = tmp_path / "prod.toml"
    prod_cfg.write_text(
        ('offline = true\n[validation]\nfail_closed_input_guard = true\n[model]\nadapter = "llama_cpp"\n'),
        encoding="utf-8",
    )
    monkeypatch.setenv("TRSQL_CONFIG", str(prod_cfg))

    # Disabling mandatory HITL in production must fail closed with ConfigError
    for bad_val in ("false", "0", "no"):
        monkeypatch.setenv("TRSQL_MANDATORY_HITL", bad_val)
        with pytest.raises(ConfigError, match="TRSQL_MANDATORY_HITL"):
            create_default_app()

    # Valid production boot (unset TRSQL_MANDATORY_HITL -> True)
    monkeypatch.delenv("TRSQL_MANDATORY_HITL", raising=False)
    monkeypatch.setattr(
        "backend.orchestration.bootstrap.create_model_adapter",
        lambda _cfg: FakeModelAdapter(["```sql\nSELECT COUNT(*) FROM dealers\n```"]),
    )
    app = create_default_app()
    client = TestClient(app)

    now = int(time.time())
    token = jwt.encode(
        {
            "sub": "u-prod-1",
            "tenant_id": "t-demo",
            "iss": "https://idp.example.local/realms/trsql",
            "aud": "trsql-api",
            "iat": now,
            "nbf": now - 5,
            "exp": now + 300,
            "roles": ["analyst"],
        },
        priv,
        algorithm="RS256",
        headers={"kid": "prod-k1"},
    )
    me = client.get("/v2/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["actor_id"] == "u-prod-1"
    assert me.json()["tenant_id"] == "t-demo"

    # Production mandatory HITL blocks direct /v1/query -> 403
    q_resp = client.post(
        "/v1/query",
        headers={"Authorization": f"Bearer {token}"},
        json={"question": "Kaç bayi var?", "connection_id": "default"},
    )
    assert q_resp.status_code == 403
