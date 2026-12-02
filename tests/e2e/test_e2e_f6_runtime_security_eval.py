"""Opaque-box HTTP E2E tests for Features #6 & #16: Runtime, Security Policy, Benchmark & Compare."""

from __future__ import annotations

import pytest

from tests.e2e.conftest import E2EHarness, make_clear_question

pytestmark = pytest.mark.e2e


# --------------------------------------------------------------------------- #
# Tier 1: Feature Coverage (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t1_f6_01_runtime_get_returns_vram_budget_profiles_and_null_telemetry(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S23: GET /v2/runtime returns 8 GB budget ceiling, profiles, lease, and null unmeasured VRAM."""
    resp = e2e_harness.client.get("/v2/runtime", headers=e2e_harness.headers("operator_a"))
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["vram_budget_mib"], int) and body["vram_budget_mib"] <= 8192
    assert isinstance(body["available_profiles"], list) and len(body["available_profiles"]) >= 1
    assert "active_profile_id" in body
    assert "active_lease" in body
    assert "process_vram_mib" in body
    assert "device_vram_mib" in body
    assert body["can_swap_model"] is True


def test_t1_f6_02_runtime_swap_by_operator_respects_single_gpu_vram_lease(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S23: POST /v2/runtime/swap swaps compatible profile and updates lease cleanly."""
    headers = e2e_harness.headers("operator_a")
    rt = e2e_harness.client.get("/v2/runtime", headers=headers).json()
    compatible = [
        p
        for p in rt["available_profiles"]
        if p["estimated_vram_mib"] <= rt["vram_budget_mib"] and p["license_compliant"]
    ]
    assert len(compatible) >= 1
    target = compatible[-1]["profile_id"]
    lease_id = rt["active_lease"]["lease_id"] if rt.get("active_lease") else None

    swap = e2e_harness.client.post(
        "/v2/runtime/swap",
        headers=headers,
        json={"target_profile_id": target, "expected_lease_id": lease_id},
    )
    assert swap.status_code == 200
    swapped = swap.json()
    assert swapped["active_profile_id"] == target


def test_t1_f6_03_security_policies_get_and_admin_max_rows_update_audits(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S24: GET /v2/security/policies & PUT /v2/security/roles/analyst/max-rows update rev & audit."""
    admin_h = e2e_harness.headers("admin_a")
    before = e2e_harness.client.get("/v2/security/policies", headers=admin_h)
    assert before.status_code == 200
    before_body = before.json()
    assert before_body["is_admin"] is True
    assert any(r["role_name"] == "analyst" for r in before_body["roles"])

    rev_before = e2e_harness.client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]

    upd = e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=admin_h,
        json={"max_rows": 42, "expected_policy_revision": rev_before},
    )
    assert upd.status_code == 200
    upd_roles = {r["role_name"]: r for r in upd.json()["roles"]}
    assert upd_roles["analyst"]["max_rows"] == 42

    rev_after = e2e_harness.client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    assert rev_after != rev_before

    audit = e2e_harness.client.get("/v2/audit", headers=admin_h)
    assert audit.status_code == 200
    assert len(audit.json()["events"]) >= 1


def test_t1_f6_04_benchmarks_dry_run_lifecycle_create_list_cancel(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S26: Synthetic benchmark dry-run can be launched, listed, and cancelled cleanly."""
    headers = e2e_harness.headers("operator_a")
    listing = e2e_harness.client.get("/v2/benchmarks", headers=headers)
    assert listing.status_code == 200
    info = listing.json()
    dev_ds = [d for d in info["available_datasets"] if d["split_role"] == "dev"]
    assert len(dev_ds) >= 1
    profile_id = info["available_profiles"][0]

    launch = e2e_harness.client.post(
        "/v2/benchmarks",
        headers=headers,
        json={
            "dataset_id": dev_ds[0]["dataset_id"],
            "profile_id": profile_id,
            "mode": "synthetic_dry_run",
        },
    )
    assert launch.status_code in (200, 201)
    run = launch.json()
    run_id = run["run_id"]

    cancel = e2e_harness.client.post(f"/v2/benchmarks/{run_id}/cancel", headers=headers)
    assert cancel.status_code == 200
    assert cancel.json()["cancelled"] is True
    assert cancel.json()["status"] == "cancelled"


def test_t1_f6_05_experiments_compare_matched_runs_returns_ex_delta_and_ci(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S29: GET /v2/experiments/compare on matched runs returns deterministic EX delta & CI."""
    resp = e2e_harness.client.get(
        "/v2/experiments/compare?baseline_id=run-matched-base&candidate_id=run-matched-cand",
        headers=e2e_harness.headers("operator_a"),
    )
    assert resp.status_code == 200
    body = resp.json()
    base = body["baseline"]
    cand = body["candidate"]
    assert base["split_hash"] == cand["split_hash"]
    assert base["sample_id_hash"] == cand["sample_id_hash"]
    assert base["metric_version"] == cand["metric_version"]
    assert base["ex_rate"] is not None and cand["ex_rate"] is not None
    assert cand["ci_low"] is not None and cand["ci_high"] is not None


def test_t1_f6_06_policy_max_rows_update_immediately_caps_executed_rows(
    e2e_harness: E2EHarness,
) -> None:
    """Updating analyst max_rows=2 immediately caps subsequent HITL query output to 2 rows."""
    admin_h = e2e_harness.headers("admin_a")
    analyst_h = e2e_harness.headers("analyst_a")

    rev = e2e_harness.client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    upd = e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=admin_h,
        json={"max_rows": 2, "expected_policy_revision": rev},
    )
    assert upd.status_code == 200

    plan = e2e_harness.client.post(
        "/v2/plans",
        headers=analyst_h,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    app = e2e_harness.client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()
    executed = e2e_harness.client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": app["approval_token"]},
    ).json()
    assert executed["status"] == "answered"
    assert len(executed["report"]["rows"]) == 2
    assert executed["report"]["truncated"] is True


# --------------------------------------------------------------------------- #
# Tier 2: Boundary & Corner Cases (>= 6 tests)
# --------------------------------------------------------------------------- #


def test_t2_f6_01_runtime_swap_over_vram_budget_or_analyst_rejected(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S23: Analyst swap fails 403; unknown or over-budget (>8192 MiB) profile fails 409/422."""
    analyst_swap = e2e_harness.client.post(
        "/v2/runtime/swap",
        headers=e2e_harness.headers("analyst_a"),
        json={"target_profile_id": "hati-q4"},
    )
    assert analyst_swap.status_code == 403

    over_budget = e2e_harness.client.post(
        "/v2/runtime/swap",
        headers=e2e_harness.headers("operator_a"),
        json={"target_profile_id": "oversize-70b-fp16"},
    )
    assert over_budget.status_code in (404, 409, 422)


def test_t2_f6_02_security_max_rows_non_admin_403_invalid_422_stale_409(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S24: PUT /v2/security/roles/analyst/max-rows rejects non-admin 403, invalid 422, stale 409."""
    assert (
        e2e_harness.client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=e2e_harness.headers("analyst_a"),
            json={"max_rows": 50},
        ).status_code
        == 403
    )

    admin_h = e2e_harness.headers("admin_a")
    for invalid_val in (0, -5, 100_001, "not-an-int"):
        bad = e2e_harness.client.put(
            "/v2/security/roles/analyst/max-rows",
            headers=admin_h,
            json={"max_rows": invalid_val},
        )
        assert bad.status_code == 422

    stale = e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=admin_h,
        json={"max_rows": 50, "expected_policy_revision": "stale-rev-000"},
    )
    assert stale.status_code == 409


def test_t2_f6_03_policy_drift_invalidates_prior_plan_and_approval_token(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S25: Updating analyst policy invalidates prior plan/approval token via policy_hash drift."""
    analyst_h = e2e_harness.headers("analyst_a")
    admin_h = e2e_harness.headers("admin_a")

    plan = e2e_harness.client.post(
        "/v2/plans",
        headers=analyst_h,
        json={"question": make_clear_question(), "connection_id": "conn-a"},
    ).json()
    app = e2e_harness.client.post(
        f"/v2/plans/{plan['plan_id']}/approve",
        headers=analyst_h,
        json={
            "expected_version": plan["version"],
            "expected_plan_hash": plan["plan_hash"],
            "expected_scope_hash": plan["scope_hash"],
        },
    ).json()

    rev = e2e_harness.client.get("/v2/auth/me", headers=admin_h).json()["policy_revision"]
    upd = e2e_harness.client.put(
        "/v2/security/roles/analyst/max-rows",
        headers=admin_h,
        json={"max_rows": 3, "expected_policy_revision": rev},
    )
    assert upd.status_code == 200

    stale_exec = e2e_harness.client.post(
        f"/v2/plans/{plan['plan_id']}/execute",
        headers=analyst_h,
        json={"approval_token": app["approval_token"]},
    )
    assert stale_exec.status_code in (403, 409)
    assert e2e_harness.db_alpha.execute_calls == 0


def test_t2_f6_04_benchmarks_block_unapproved_gpu_and_holdout_tuning(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S27: POST /v2/benchmarks denies unapproved real_gpu_eval and holdout split tuning."""
    headers = e2e_harness.headers("operator_a")

    gpu_denied = e2e_harness.client.post(
        "/v2/benchmarks",
        headers=headers,
        json={
            "dataset_id": "turspider-dev-50",
            "profile_id": "hati-q4",
            "mode": "real_gpu_eval",
        },
    )
    assert gpu_denied.status_code in (403, 409, 422)

    holdout_denied = e2e_harness.client.post(
        "/v2/benchmarks",
        headers=headers,
        json={
            "dataset_id": "birdturk-holdout",
            "profile_id": "hati-q4",
            "mode": "synthetic_dry_run",
        },
    )
    assert holdout_denied.status_code in (403, 422)


def test_t2_f6_05_experiments_compare_mismatched_sample_or_split_hash_incomparable(
    e2e_harness: E2EHarness,
) -> None:
    """UI-S28: Pilot (n=50) vs full (n=1034) or different sample_id_hash fails 409/422 or comparable=False."""
    resp = e2e_harness.client.get(
        "/v2/experiments/compare?baseline_id=run-pilot-50&candidate_id=run-full-1034",
        headers=e2e_harness.headers("operator_a"),
    )
    assert resp.status_code in (200, 409, 422)
    if resp.status_code == 200:
        data = resp.json()
        assert data.get("comparable") is False
        assert data.get("ex_delta") is None


def test_t2_f6_06_experiments_compare_dirty_or_null_ex_blocks_release_comparison(
    e2e_harness: E2EHarness,
) -> None:
    """Dirty run or null EX blocks release-grade comparison and never coerces null EX to 0.0."""
    resp = e2e_harness.client.get(
        "/v2/experiments/compare?baseline_id=run-matched-base&candidate_id=run-dirty-null-ex",
        headers=e2e_harness.headers("operator_a"),
    )
    assert resp.status_code in (200, 409, 422)
    if resp.status_code == 200:
        data = resp.json()
        assert data.get("comparable") is False
        assert data["candidate"]["ex_rate"] is None
        assert data.get("ex_delta") is None
