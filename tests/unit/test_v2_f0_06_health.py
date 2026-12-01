"""Tests for V2/F0.06 — Liveness, readiness, and authorized health details."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.api import ComponentHealth, ComponentStatus, create_app
from backend.auth import StaticAuthProvider
from backend.core.contracts import AuthContext


def _auth_users() -> tuple[AuthContext, AuthContext]:
    analyst = AuthContext(
        user_id="u-analyst",
        tenant_id="t-demo",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"dealers"}),
        max_rows=100,
    )
    admin = AuthContext(
        user_id="u-admin",
        tenant_id="t-demo",
        roles=frozenset({"admin"}),
        allowed_tables=frozenset({"dealers"}),
        max_rows=100,
    )
    return analyst, admin


def test_v2_f0_06_healthy_components_return_ready() -> None:
    """V2-T-F0.06-01: Healthy DB/model/RAG/registry probes yield ready=True and 200."""
    analyst, admin = _auth_users()
    fixed_time = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    app = create_app(
        pipeline=None,  # type: ignore[arg-type]
        auth_provider=StaticAuthProvider({"tok-analyst": analyst, "tok-admin": admin}),
        readiness_probes={
            "database": lambda: True,
            "model": lambda: True,
            "rag": lambda: True,
            "registry": lambda: True,
        },
        now=lambda: fixed_time,
    )
    client = TestClient(app)

    assert client.get("/live").json() == {"status": "ok"}
    r_ready = client.get("/ready")
    assert r_ready.status_code == 200
    assert r_ready.json() == {"status": "ready", "ready": True}

    r_details = client.get("/ready/details", headers={"Authorization": "Bearer tok-admin"})
    assert r_details.status_code == 200
    body = r_details.json()
    assert body["ready"] is True
    assert body["status"] == "ok"
    assert len(body["components"]) == 4


def test_v2_f0_06_degraded_or_failing_dependency_returns_503_without_secrets() -> None:
    """V2-T-F0.06-02: DB or embedding failure returns 503 with zero secret/DSN leakage."""
    analyst, admin = _auth_users()

    def _failing_db() -> bool:
        raise RuntimeError("postgresql://admin:supersecret@db.internal:5432/prod")

    app = create_app(
        pipeline=None,  # type: ignore[arg-type]
        auth_provider=StaticAuthProvider({"tok-analyst": analyst, "tok-admin": admin}),
        readiness_probes={
            "database": _failing_db,
            "embedding": lambda: ComponentHealth(
                name="embedding",
                status=ComponentStatus.DEGRADED,
                message="hash yedeği etkin",
            ),
        },
    )
    client = TestClient(app)

    assert client.get("/live").status_code == 200

    r_ready = client.get("/ready")
    assert r_ready.status_code == 503
    assert r_ready.json() == {"status": "not_ready", "ready": False}
    assert "supersecret" not in r_ready.text
    assert "db.internal" not in r_ready.text

    # Anonymous and non-admin callers cannot access detailed health
    assert client.get("/ready/details").status_code == 401
    assert client.get("/ready/details", headers={"Authorization": "Bearer tok-analyst"}).status_code == 403

    r_admin = client.get("/ready/details", headers={"Authorization": "Bearer tok-admin"})
    assert r_admin.status_code == 503
    assert "supersecret" not in r_admin.text
    assert "db.internal" not in r_admin.text
