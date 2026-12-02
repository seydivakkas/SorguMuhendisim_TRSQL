"""Opaque-box HTTP E2E tests for Features #1 & #13: Exact-SQL HITL Binding & Execution."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest

from backend.core import DeploymentMode
from tests.e2e.conftest import (
    ALPHA_DIRECT_SQL,
    FORBIDDEN_SALARIES_SQL,
    SENTINEL_ALPHA,
    E2EHarness,
    build_e2e_harness,
    find_header_ci,
    make_ambiguous_question,
    make_clear_question,
    make_security_question,
)

pytestmark = pytest.mark.e2e


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t1_f1_01_plan_approve_execute_exact_sql_zero_llm_regen(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S07: /v2/plans -> /approve -> /execute binds exact SQL with zero LLM regeneration."""
    headers = e2e_harness.headers("analyst_a")

    plan_resp = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    )
    assert plan_resp.status_code in (200, 201)
    plan_data = plan_resp.json()
    assert plan_data["status"] == "preview_ready"
    assert isinstance(plan_data["plan_id"], str) and plan_data["plan_id"]
    assert plan_data["version"] >= 1
    assert len(plan_data["plan_hash"]) == 64
    assert len(plan_data["scope_hash"]) == 64
    assert len(plan_data["policy_hash"]) == 64
    assert "SELECT" in plan_data["sql_preview"].upper()
    assert "tables" in plan_data["preview"]
    assert e2e_harness.db_alpha.execute_calls == 0

    prompts_after_plan = len(e2e_harness.model.prompts)

    approve_resp = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    )
    assert approve_resp.status_code == 200
    approve_data = approve_resp.json()
    assert approve_data["status"] == "approved"
    assert isinstance(approve_data["approval_token"], str) and approve_data["approval_token"]
    assert len(approve_data["sql_sha256"]) == 64
    assert e2e_harness.db_alpha.execute_calls == 0
    assert len(e2e_harness.model.prompts) == prompts_after_plan

    exec_resp = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=headers,
        json={"approval_token": approve_data["approval_token"]},
    )
    assert exec_resp.status_code == 200
    exec_data = exec_resp.json()
    assert exec_data["status"] == "answered"
    assert exec_data["report"] is not None
    assert SENTINEL_ALPHA in str(exec_data["report"]["rows"])
    assert len(e2e_harness.model.prompts) == prompts_after_plan
    assert e2e_harness.db_alpha.execute_calls == 1
    assert e2e_harness.db_alpha.executed_sqls[-1].strip() == plan_data["sql_preview"].strip()


def test_t1_f1_02_ambiguous_question_clarifies_then_session_turn_plans(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S10: Ambiguous question yields needs_clarification; follow-up turn produces preview without exec."""
    headers = e2e_harness.headers("analyst_a")

    amb_resp = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={
            "question": make_ambiguous_question(),
            "connection_id": "conn-a",
            "session_id": "sess-clarify-1",
        },
    )
    assert amb_resp.status_code in (200, 201)
    amb_data = amb_resp.json()
    assert amb_data["status"] == "needs_clarification"
    assert amb_data.get("clarification_questions")
    assert len(e2e_harness.model.prompts) == 0
    assert e2e_harness.db_alpha.execute_calls == 0

    turn_resp = e2e_harness.client.post(
        "/v2/sessions/sess-clarify-1/turns",
        headers=headers,
        json={
            "question": make_clear_question(),
            "connection_id": "conn-a",
            "expected_revision": 1,
        },
    )
    assert turn_resp.status_code == 200
    turn_data = turn_resp.json()
    plan = turn_data.get("plan") or turn_data
    assert plan["status"] == "preview_ready"
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t1_f1_03_security_question_rejected_without_denied_identifier_leak(
    e2e_harness: E2EHarness,
) -> None:
    """Security-violating plan is rejected without leaking denied table/column names and cannot execute."""
    headers = e2e_harness.headers("analyst_a")

    resp = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_security_question(), "connection_id": "conn-a"},
    )
    assert resp.status_code in (200, 403, 422)
    body_text = resp.text.lower()
    assert "salaries" not in body_text
    assert "tax_number" not in body_text
    assert e2e_harness.db_alpha.execute_calls == 0

    if resp.status_code == 200:
        data = resp.json()
        assert data["status"] == "rejected"
        if data.get("plan_id"):
            approve_resp = e2e_harness.client.post(
                f"/v2/plans/{data['plan_id']}/approve",
                headers=headers,
                json={
                    "expected_version": data.get("version", 1),
                    "expected_plan_hash": data.get("plan_hash", "0" * 64),
                    "expected_scope_hash": data.get("scope_hash", "0" * 64),
                },
            )
            assert approve_resp.status_code in (403, 409, 422)


def test_t1_f1_04_hardened_v1_plan_commit_and_query_approved_exact_sql(
    e2e_harness: E2EHarness,
) -> None:
    """Hardened /v1/plan/commit rejects forbidden SQL and /v1/query/approved runs exact SQL via L6->L7."""
    headers = e2e_harness.headers("analyst_a")

    schema_resp = e2e_harness.client.get("/v2/connections/conn-a/schema", headers=headers)
    assert schema_resp.status_code == 200
    scope_hash = schema_resp.json()["scope_hash"]

    bad_commit = e2e_harness.client.post(
        "/v1/plan/commit",
        headers=headers,
        json={
            "connection_id": "conn-a",
            "scope_hash": scope_hash,
            "dialect": "sqlite",
            "sql": FORBIDDEN_SALARIES_SQL,
        },
    )
    assert bad_commit.status_code in (403, 422)
    assert e2e_harness.db_alpha.execute_calls == 0

    good_commit = e2e_harness.client.post(
        "/v1/plan/commit",
        headers=headers,
        json={
            "connection_id": "conn-a",
            "scope_hash": scope_hash,
            "dialect": "sqlite",
            "sql": ALPHA_DIRECT_SQL,
        },
    )
    assert good_commit.status_code == 200
    commit_data = good_commit.json()
    prompts_before = len(e2e_harness.model.prompts)

    exec_resp = e2e_harness.client.post(
        "/v1/query/approved",
        headers=headers,
        json={
            "token_id": commit_data["token_id"],
            "question": make_clear_question(),
            "connection_id": "conn-a",
            "scope_hash": commit_data["scope_hash"],
            "expected_sql": ALPHA_DIRECT_SQL,
        },
    )
    assert exec_resp.status_code == 200
    exec_data = exec_resp.json()
    assert exec_data["status"] == "answered"
    assert SENTINEL_ALPHA in str(exec_data["report"]["rows"])
    assert len(e2e_harness.model.prompts) == prompts_before
    assert e2e_harness.db_alpha.execute_calls == 1


def test_t1_f1_05_production_blocks_direct_v1_query_dev_allows_synthetic(
    tmp_path: Path,
    block_outbound_network: None,
    e2e_harness: E2EHarness,
) -> None:
    """UI-S12: Production mode denies direct POST /v1/query; dev mode permits synthetic demo path."""
    del block_outbound_network
    prod = build_e2e_harness(
        tmp_path / "prod_mode",
        deployment_mode=DeploymentMode.PRODUCTION,
        fail_closed_ownership=True,
    )
    prod_resp = prod.client.post(
        "/v1/query",
        headers=prod.headers("analyst_a"),
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    )
    assert prod_resp.status_code in (403, 410, 422)
    assert prod.db_alpha.execute_calls == 0

    dev_resp = e2e_harness.client.post(
        "/v1/query",
        headers=e2e_harness.headers("analyst_a"),
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    )
    assert dev_resp.status_code == 200
    assert dev_resp.json()["status"] == "answered"


def test_t1_f1_06_multi_turn_session_preserves_scope_and_increments_revision(
    e2e_harness: E2EHarness,
) -> None:
    """Multi-turn /v2/sessions/{id}/turns increments revision and updates plan deterministically."""
    headers = e2e_harness.headers("analyst_a")

    t1 = e2e_harness.client.post(
        "/v2/sessions/sess-multi-1/turns",
        headers=headers,
        json={
            "question": make_clear_question("Trabzon"),
            "connection_id": "conn-a",
            "expected_revision": 0,
        },
    )
    assert t1.status_code == 200
    d1 = t1.json()
    assert d1["session_id"] == "sess-multi-1"
    assert d1["revision"] >= 1

    t2 = e2e_harness.client.post(
        "/v2/sessions/sess-multi-1/turns",
        headers=headers,
        json={
            "question": make_clear_question("Rize"),
            "connection_id": "conn-a",
            "expected_revision": d1["revision"],
        },
    )
    assert t2.status_code == 200
    d2 = t2.json()
    assert d2["revision"] == d1["revision"] + 1
    assert e2e_harness.db_alpha.execute_calls == 0


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t2_f1_01_approve_rejects_mismatched_hash_version_or_scope_with_409(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S08: Mismatched expected_plan_hash, expected_version, or expected_scope_hash returns 409."""
    headers = e2e_harness.headers("analyst_a")
    plan_data = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()

    bad_hash = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": "0" * 64,
            "expected_scope_hash": plan_data["scope_hash"],
        },
    )
    assert bad_hash.status_code == 409

    bad_ver = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"] + 50,
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    )
    assert bad_ver.status_code == 409

    bad_scope = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": "f" * 64,
        },
    )
    assert bad_scope.status_code == 409
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f1_02_approval_token_replay_rejected_with_zero_second_execution(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S09: Single-use approval token cannot be replayed on /v2/plans/{id}/execute."""
    headers = e2e_harness.headers("analyst_a")
    plan_data = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    approve_data = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    ).json()

    first = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=headers,
        json={"approval_token": approve_data["approval_token"]},
    )
    assert first.status_code == 200
    assert e2e_harness.db_alpha.execute_calls == 1

    replay = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=headers,
        json={"approval_token": approve_data["approval_token"]},
    )
    assert replay.status_code in (403, 409)
    assert e2e_harness.db_alpha.execute_calls == 1


def test_t2_f1_03_concurrent_double_click_execute_allows_at_most_one(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S09: Concurrent /execute calls with identical approval_token yield at most one execution."""
    headers = e2e_harness.headers("analyst_a")
    plan_data = e2e_harness.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    approve_data = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    ).json()

    def _fire() -> int:
        resp = e2e_harness.client.post(
            f"/v2/plans/{plan_data['plan_id']}/execute",
            headers=headers,
            json={"approval_token": approve_data["approval_token"]},
        )
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(pool.map(lambda _i: _fire(), range(2)))

    assert statuses[0] == 200
    assert statuses[1] in (403, 409)
    assert e2e_harness.db_alpha.execute_calls == 1


def test_t2_f1_04_cross_user_cross_tenant_and_expired_approval_rejected(
    e2e_harness: E2EHarness,
) -> None:
    """Another user/tenant or expired approval token cannot approve or execute analyst_a's plan."""
    headers_a = e2e_harness.headers("analyst_a")
    plan_data = e2e_harness.client.post(
        "/v2/plans",
        headers=headers_a,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()

    other_user_approve = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=e2e_harness.headers("analyst_a2"),
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    )
    assert other_user_approve.status_code == 403

    approve_data = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/approve",
        headers=headers_a,
        json={
            "expected_version": plan_data["version"],
            "expected_plan_hash": plan_data["plan_hash"],
            "expected_scope_hash": plan_data["scope_hash"],
        },
    ).json()

    cross_tenant_exec = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=e2e_harness.headers("analyst_b"),
        json={"approval_token": approve_data["approval_token"]},
    )
    assert cross_tenant_exec.status_code == 403

    same_tenant_other_exec = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=e2e_harness.headers("analyst_a2"),
        json={"approval_token": approve_data["approval_token"]},
    )
    assert same_tenant_other_exec.status_code == 403

    e2e_harness.clock[0] = e2e_harness.clock[0] + timedelta(seconds=601)
    expired_exec = e2e_harness.client.post(
        f"/v2/plans/{plan_data['plan_id']}/execute",
        headers=headers_a,
        json={"approval_token": approve_data["approval_token"]},
    )
    assert expired_exec.status_code in (401, 403, 409)
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f1_05_input_boundaries_401_422_413_and_429_retry_after(
    tmp_path: Path,
    block_outbound_network: None,
) -> None:
    """UI-S38: 401 unauthenticated, 422 empty, 413 oversized payload, and 429 rate-limit + Retry-After."""
    del block_outbound_network
    tight = build_e2e_harness(
        tmp_path / "tight_limits",
        rate_limit_per_minute=2,
        max_payload_bytes=512,
    )
    headers = tight.headers("analyst_a")

    unauth = tight.client.post(
        "/v2/plans",
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    )
    assert unauth.status_code == 401

    empty = tight.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": "", "connection_id": "conn-a"},
    )
    assert empty.status_code == 422

    oversized = tight.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": "a" * 800, "connection_id": "conn-a"},
    )
    assert oversized.status_code == 413

    for _ in range(2):
        ok = tight.client.post(
            "/v2/plans",
            headers=headers,
            json={"question": make_clear_question(), "connection_id": "conn-a"},
        )
        assert ok.status_code in (200, 201)

    throttled = tight.client.post(
        "/v2/plans",
        headers=headers,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    )
    assert throttled.status_code == 429
    retry_after = find_header_ci(dict(throttled.headers), "retry-after")
    assert retry_after is not None and int(retry_after) >= 1


def test_t2_f1_06_tampered_v1_query_approved_rejected_and_consumes_token(
    e2e_harness: E2EHarness,
) -> None:
    """Tampered expected_sql on /v1/query/approved fails with 403 and consumes token atomically."""
    headers = e2e_harness.headers("analyst_a")
    schema_resp = e2e_harness.client.get("/v2/connections/conn-a/schema", headers=headers)
    assert schema_resp.status_code == 200
    scope_hash = schema_resp.json()["scope_hash"]

    commit_data = e2e_harness.client.post(
        "/v1/plan/commit",
        headers=headers,
        json={
            "connection_id": "conn-a",
            "scope_hash": scope_hash,
            "dialect": "sqlite",
            "sql": ALPHA_DIRECT_SQL,
        },
    ).json()

    tampered = e2e_harness.client.post(
        "/v1/query/approved",
        headers=headers,
        json={
            "token_id": commit_data["token_id"],
            "question": make_clear_question(),
            "connection_id": "conn-a",
            "scope_hash": commit_data["scope_hash"],
            "expected_sql": "SELECT 1",
        },
    )
    assert tampered.status_code == 403
    assert e2e_harness.db_alpha.execute_calls == 0

    replay_after_tamper = e2e_harness.client.post(
        "/v1/query/approved",
        headers=headers,
        json={
            "token_id": commit_data["token_id"],
            "question": make_clear_question(),
            "connection_id": "conn-a",
            "scope_hash": commit_data["scope_hash"],
            "expected_sql": ALPHA_DIRECT_SQL,
        },
    )
    assert replay_after_tamper.status_code == 403
    assert e2e_harness.db_alpha.execute_calls == 0
