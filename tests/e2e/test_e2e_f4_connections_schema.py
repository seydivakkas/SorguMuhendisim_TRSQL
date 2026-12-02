"""Opaque-box HTTP E2E tests for Features #4 & #14: Connections & Scoped Schema/Graph APIs."""

from __future__ import annotations

import pytest

from backend.core import ConnectionDescriptor, Dialect
from tests.e2e.conftest import (
    SENTINEL_ALPHA,
    SENTINEL_BETA,
    E2EHarness,
    find_header_ci,
    make_clear_question,
)

pytestmark = pytest.mark.e2e


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 5 tests)
# --------------------------------------------------------------------------- #


def test_t1_f4_01_list_and_create_v2_connections_scoped_and_secret_safe(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S13: GET /v2/connections is tenant-scoped; POST /v2/connections hides secret_ref."""
    analyst_resp = e2e_harness.client.get("/v2/connections", headers=e2e_harness.headers("analyst_a"))
    assert analyst_resp.status_code == 200
    body = analyst_resp.json()
    conns = body["connections"] if isinstance(body, dict) and "connections" in body else body
    conn_ids = {c["connection_id"] for c in conns}
    assert "conn-a" in conn_ids
    assert "conn-b" not in conn_ids
    assert "postgresql://" not in analyst_resp.text.lower()

    create_resp = e2e_harness.client.post(
        "/v2/connections",
        headers=e2e_harness.headers("admin_a"),
        json={
            "connection_id": "conn-a-replica",
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_ALPHA_REPLICA_RO",
            "allowed_schemas": ["main"],
            "enabled": True,
        },
    )
    assert create_resp.status_code in (200, 201)
    created_text = create_resp.text.lower()
    assert "password=" not in created_text
    assert "postgresql://" not in created_text


def test_t1_f4_02_select_connection_routes_real_adapter_sentinels(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S13: Selecting conn-a vs conn-b dispatches real SQLite adapters with distinct sentinel rows."""
    sel_a = e2e_harness.client.post(
        "/v2/connections/conn-a/select",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert sel_a.status_code == 200
    assert sel_a.json()["active_connection_id"] == "conn-a"

    plan_a = e2e_harness.client.post(
        "/v2/plans",
        headers=e2e_harness.headers("analyst_a"),
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    app_a = e2e_harness.client.post(
        f"/v2/plans/{plan_a['plan_id']}/approve",
        headers=e2e_harness.headers("analyst_a"),
        json={
            "expected_version": plan_a["version"],
            "expected_plan_hash": plan_a["plan_hash"],
            "expected_scope_hash": plan_a["scope_hash"],
        },
    ).json()
    exec_a = e2e_harness.client.post(
        f"/v2/plans/{plan_a['plan_id']}/execute",
        headers=e2e_harness.headers("analyst_a"),
        json={"approval_token": app_a["approval_token"]},
    ).json()
    assert exec_a["status"] == "answered"
    assert SENTINEL_ALPHA in str(exec_a["report"]["rows"])
    assert SENTINEL_BETA not in str(exec_a["report"]["rows"])

    sel_b = e2e_harness.client.post(
        "/v2/connections/conn-b/select",
        headers=e2e_harness.headers("analyst_b"),
    )
    assert sel_b.status_code == 200
    assert sel_b.json()["active_connection_id"] == "conn-b"

    plan_b = e2e_harness.client.post(
        "/v2/plans",
        headers=e2e_harness.headers("analyst_b"),
        json={"question": "En çok sipariş tutarı olan müşteriler hangileri?", "connection_id": "conn-b"},
    ).json()
    app_b = e2e_harness.client.post(
        f"/v2/plans/{plan_b['plan_id']}/approve",
        headers=e2e_harness.headers("analyst_b"),
        json={
            "expected_version": plan_b["version"],
            "expected_plan_hash": plan_b["plan_hash"],
            "expected_scope_hash": plan_b["scope_hash"],
        },
    ).json()
    exec_b = e2e_harness.client.post(
        f"/v2/plans/{plan_b['plan_id']}/execute",
        headers=e2e_harness.headers("analyst_b"),
        json={"approval_token": app_b["approval_token"]},
    ).json()
    assert exec_b["status"] == "answered"
    assert SENTINEL_BETA in str(exec_b["report"]["rows"])
    assert SENTINEL_ALPHA not in str(exec_b["report"]["rows"])


def test_t1_f4_03_scoped_schema_returns_hashes_and_excludes_denied_objects(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S17: GET /v2/connections/conn-a/schema returns schema/policy/scope hashes without denied objects."""
    resp = e2e_harness.client.get(
        "/v2/connections/conn-a/schema",
        headers=e2e_harness.headers("analyst_a"),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["connection_id"] == "conn-a"
    assert len(data["schema_hash"]) == 64
    assert len(data["scope_hash"]) == 64
    assert "entries" in data and len(data["entries"]) > 0

    text_lower = resp.text.lower()
    assert "salaries" not in text_lower
    assert "tax_number" not in text_lower
    assert "dealers" in text_lower
    assert "sales" in text_lower


def test_t1_f4_04_schema_graph_returns_qualified_nodes_and_composite_fk_edges(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S15: GET /v2/connections/conn-b/schema/graph returns qualified nodes and composite FK pairs."""
    resp = e2e_harness.client.get(
        "/v2/connections/conn-b/schema/graph",
        headers=e2e_harness.headers("analyst_b"),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["connection_id"] == "conn-b"
    assert len(data["scope_hash"]) == 64

    node_tables = {n["table_name"].lower() for n in data["nodes"]}
    assert {"customers", "orders"}.issubset(node_tables)
    assert "internal_payroll" not in node_tables

    edges = data["edges"]
    assert any(
        set(e["from_columns"]) == {"tenant_code", "customer_id"}
        and set(e["to_columns"]) == {"tenant_code", "customer_id"}
        and e["cardinality"] in ("1:1", "N:1", "1:N", "unknown")
        for e in edges
    )


def test_t1_f4_05_schema_etag_and_scope_hash_change_with_role_policy(
    e2e_harness: E2EHarness,
) -> None:
    """GET /v2/connections/conn-a/schema produces distinct scope_hash/ETag across roles."""
    resp_analyst = e2e_harness.client.get(
        "/v2/connections/conn-a/schema",
        headers=e2e_harness.headers("analyst_a"),
    )
    resp_admin = e2e_harness.client.get(
        "/v2/connections/conn-a/schema",
        headers=e2e_harness.headers("admin_a"),
    )
    assert resp_analyst.status_code == 200
    assert resp_admin.status_code == 200
    assert resp_analyst.json()["scope_hash"] != resp_admin.json()["scope_hash"]

    etag = find_header_ci(dict(resp_analyst.headers), "etag")
    if etag is not None:
        assert etag != find_header_ci(dict(resp_admin.headers), "etag")


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t2_f4_01_unknown_or_disabled_connection_never_falls_back_to_default_db(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S14: Unknown or disabled connection_id returns 404/403 and never falls back to conn-a."""
    e2e_harness.registry.register(
        ConnectionDescriptor(
            connection_id="conn-disabled",
            tenant_id="t-alpha",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_DISABLED",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=False,
        ),
        lambda _d: e2e_harness.db_alpha,
    )
    headers = e2e_harness.headers("analyst_a")

    for conn_id in ("conn-unknown-999", "conn-disabled"):
        sel = e2e_harness.client.post(f"/v2/connections/{conn_id}/select", headers=headers)
        assert sel.status_code in (403, 404)

        sch = e2e_harness.client.get(f"/v2/connections/{conn_id}/schema", headers=headers)
        assert sch.status_code in (403, 404)

        pln = e2e_harness.client.post(
            "/v2/plans",
            headers=headers,
            json={"question": make_clear_question(), "connection_id": conn_id},
        )
        assert pln.status_code in (403, 404)

    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f4_02_create_connection_rejects_plaintext_dsn_and_non_admin(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S14: POST /v2/connections rejects non-admin (403) and plaintext DSN/password/path (422)."""
    non_admin = e2e_harness.client.post(
        "/v2/connections",
        headers=e2e_harness.headers("analyst_a"),
        json={"connection_id": "c-new", "dialect": "sqlite", "secret_ref": "env:NEW"},
    )
    assert non_admin.status_code == 403

    for bad_ref in (
        "postgresql://user:pass@localhost:5432/prod",
        "password=mysecret",
        "/var/data/prod.sqlite",
    ):
        resp = e2e_harness.client.post(
            "/v2/connections",
            headers=e2e_harness.headers("admin_a"),
            json={"connection_id": "c-bad", "dialect": "postgres", "secret_ref": bad_ref},
        )
        assert resp.status_code == 422


def test_t2_f4_03_denied_table_fk_and_denied_column_stripped_from_schema_and_graph(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S16: FK edges to denied table (sales -> salaries) and denied columns are stripped from wire."""
    headers = e2e_harness.headers("analyst_a")

    sch = e2e_harness.client.get("/v2/connections/conn-a/schema", headers=headers)
    assert sch.status_code == 200
    assert "salaries" not in sch.text.lower()
    assert "tax_number" not in sch.text.lower()

    graph = e2e_harness.client.get("/v2/connections/conn-a/schema/graph", headers=headers)
    assert graph.status_code == 200
    graph_lower = graph.text.lower()
    assert "salaries" not in graph_lower
    assert "tax_number" not in graph_lower
    for edge in graph.json()["edges"]:
        assert edge["from_table"].lower() != "salaries"
        assert edge["to_table"].lower() != "salaries"


def test_t2_f4_04_cross_tenant_schema_and_graph_access_rejected(
    e2e_harness: E2EHarness,
) -> None:
    """Cross-tenant request (analyst_a -> conn-b) returns 403 and zero t-beta metadata."""
    headers_a = e2e_harness.headers("analyst_a")

    sch = e2e_harness.client.get("/v2/connections/conn-b/schema", headers=headers_a)
    assert sch.status_code == 403
    assert "customers" not in sch.text.lower()

    graph = e2e_harness.client.get("/v2/connections/conn-b/schema/graph", headers=headers_a)
    assert graph.status_code == 403
    assert "customers" not in graph.text.lower()


def test_t2_f4_05_turkish_locale_schema_search_handles_dotted_i_without_leak(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S17: Turkish locale search (?q=İ / ?q=SATIŞ / ?q=vergi) never leaks denied columns."""
    headers = e2e_harness.headers("analyst_a")

    for query_param in ("BAYİ", "dealer", "tax_number", "salaries"):
        resp = e2e_harness.client.get(
            f"/v2/connections/conn-a/schema?q={query_param}",
            headers=headers,
        )
        assert resp.status_code == 200
        lowered = resp.text.lower()
        assert "salaries" not in lowered
        assert "tax_number" not in lowered


def test_t2_f4_06_connection_optimistic_conflict_returns_409(
    e2e_harness: E2EHarness,
) -> None:
    """Stale expected_revision on connection mutation returns 409 Conflict."""
    headers = e2e_harness.headers("admin_a")
    e2e_harness.client.post(
        "/v1/connections",
        headers=headers,
        json={
            "connection_id": "conn-conflict-1",
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_CONF",
            "allowed_schemas": ["main"],
        },
    )
    upd = e2e_harness.client.put(
        "/v1/connections/conn-conflict-1",
        headers=headers,
        json={
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_CONF_V2",
            "allowed_schemas": ["main"],
            "enabled": True,
            "expected_revision": 1,
        },
    )
    assert upd.status_code == 200

    stale = e2e_harness.client.put(
        "/v1/connections/conn-conflict-1",
        headers=headers,
        json={
            "dialect": "sqlite",
            "secret_ref": "env:TRSQL_CONF_V3",
            "allowed_schemas": ["main"],
            "enabled": True,
            "expected_revision": 1,
        },
    )
    assert stale.status_code == 409
