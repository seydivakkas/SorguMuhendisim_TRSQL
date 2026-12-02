"""Tests for V2/F6.02 tenant-scoped connection CRUD API, RBAC, audit, and conflicts."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import ConnectionAdminService, create_connections_router
from backend.auth import StaticAuthProvider
from backend.core import AuthContext, ConnectionDescriptor
from backend.database_adapters import SQLiteAdapter
from backend.observability import InMemoryAuditSink
from backend.orchestration import ConnectionRegistry


def _build_client(active_jobs: dict[str, int] | None = None) -> tuple[TestClient, InMemoryAuditSink]:
    registry = ConnectionRegistry()
    sink = InMemoryAuditSink()
    jobs = active_jobs if active_jobs is not None else {}

    def factory(_desc: ConnectionDescriptor) -> SQLiteAdapter:
        return SQLiteAdapter(":memory:")

    service = ConnectionAdminService(
        registry,
        factory,
        audit_sink=sink,
        active_job_counter=lambda tid, cid: jobs.get(f"{tid}:{cid}", 0),
    )
    provider = StaticAuthProvider(
        {
            "admin-token": AuthContext(
                user_id="admin-1",
                tenant_id="tenant-acme",
                roles=("admin",),
                allowed_tables=(),
            ),
            "analyst-token": AuthContext(
                user_id="analyst-1",
                tenant_id="tenant-acme",
                roles=("analyst",),
                allowed_tables=(),
            ),
            "beta-admin-token": AuthContext(
                user_id="admin-beta",
                tenant_id="tenant-beta",
                roles=("admin",),
                allowed_tables=(),
            ),
        }
    )
    app = FastAPI()
    app.include_router(create_connections_router(service, provider))
    return TestClient(app), sink


def test_v2_t_f6_02_01_admin_crud_audit_and_non_admin_rejection() -> None:
    """V2-T-F6.02-01: Admin CRUD works with audit log; non-admin gets 403 and raw DSN is rejected."""
    client, sink = _build_client()

    unauth = client.post(
        "/v1/connections",
        headers={"Authorization": "Bearer analyst-token"},
        json={
            "connection_id": "conn-erp",
            "dialect": "postgres",
            "secret_ref": "env:ERP_DSN",
        },
    )
    assert unauth.status_code == 403

    bad_secret = client.post(
        "/v1/connections",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "connection_id": "conn-erp",
            "dialect": "postgres",
            "secret_ref": "postgresql://user:pass@db:5432/erp",
        },
    )
    assert bad_secret.status_code == 422

    created = client.post(
        "/v1/connections",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "connection_id": "conn-erp",
            "dialect": "postgres",
            "secret_ref": "vault:erp_ro",
            "allowed_schemas": ["erp", "public"],
        },
    )
    assert created.status_code == 201
    payload = created.json()
    assert payload["revision"] == 1
    assert payload["secret_ref"] == "vault:erp_ro"  # noqa: S105
    assert "password" not in str(payload).lower()

    listed = client.get("/v1/connections", headers={"Authorization": "Bearer admin-token"})
    assert listed.status_code == 200
    assert [c["connection_id"] for c in listed.json()] == ["conn-erp"]
    assert any(ev.stage == "connection_admin" and ev.status == "created" for ev in sink.events)


def test_v2_t_f6_02_02_optimistic_version_conflict_and_active_job_delete_block() -> None:
    """V2-T-F6.02-02: Stale revision updates fail with 409; active jobs block deletion with 409."""
    jobs: dict[str, int] = {"tenant-acme:conn-erp": 2}
    client, sink = _build_client(active_jobs=jobs)

    created = client.post(
        "/v1/connections",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "connection_id": "conn-erp",
            "dialect": "postgres",
            "secret_ref": "env:ERP_DSN",
        },
    )
    assert created.status_code == 201

    updated = client.put(
        "/v1/connections/conn-erp",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "dialect": "postgres",
            "secret_ref": "env:ERP_DSN_V2",
            "allowed_schemas": ["erp"],
            "enabled": True,
            "expected_revision": 1,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["revision"] == 2

    stale_update = client.put(
        "/v1/connections/conn-erp",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "dialect": "postgres",
            "secret_ref": "env:ERP_DSN_V3",
            "allowed_schemas": ["erp"],
            "enabled": True,
            "expected_revision": 1,
        },
    )
    assert stale_update.status_code == 409

    blocked_delete = client.delete(
        "/v1/connections/conn-erp?expected_revision=2",
        headers={"Authorization": "Bearer admin-token"},
    )
    assert blocked_delete.status_code == 409

    jobs["tenant-acme:conn-erp"] = 0
    deleted = client.delete(
        "/v1/connections/conn-erp?expected_revision=2",
        headers={"Authorization": "Bearer admin-token"},
    )
    assert deleted.status_code == 200
    assert any(ev.status == "deleted" for ev in sink.events)


def test_v2_t_f6_02_03_cross_tenant_admin_cannot_update_or_delete_other_tenant_connection() -> None:
    """Admin in tenant-beta gets 403 attempting PUT/DELETE on tenant-acme's connection."""
    client, _ = _build_client()
    created = client.post(
        "/v1/connections",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "connection_id": "conn-erp",
            "dialect": "postgres",
            "secret_ref": "env:ERP_DSN",
        },
    )
    assert created.status_code == 201

    assert (
        client.put(
            "/v1/connections/conn-erp",
            headers={"Authorization": "Bearer beta-admin-token"},
            json={
                "dialect": "postgres",
                "secret_ref": "env:ERP_DSN_HIJACK",
                "allowed_schemas": ["erp"],
                "enabled": True,
                "expected_revision": 1,
            },
        ).status_code
        == 403
    )
    assert (
        client.delete(
            "/v1/connections/conn-erp?expected_revision=1",
            headers={"Authorization": "Bearer beta-admin-token"},
        ).status_code
        == 403
    )
    assert [
        c["connection_id"]
        for c in client.get("/v1/connections", headers={"Authorization": "Bearer admin-token"}).json()
    ] == ["conn-erp"]
