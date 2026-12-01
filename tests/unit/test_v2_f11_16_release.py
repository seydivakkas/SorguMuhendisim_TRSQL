"""Tests for V2/F11.16 offline ReleaseCandidate verification, checksums, and zero network gate."""

from __future__ import annotations

from pathlib import Path

from deployment.release_candidate import (
    OfflineAssetManifest,
    evaluate_release_candidate,
    verify_local_asset_checksums,
)
from deployment.verify_models import compute_sha256


def test_v2_t_f11_16_01_and_v2_x_11_offline_30_scenarios_ready(tmp_path: Path) -> None:
    """V2-T-F11.16-01 & V2-X-11: Local wheel/model checksums, zero external calls, rollback, >=30 E2E pass."""
    wheel = tmp_path / "trsql-2.0.0-py3-none-any.whl"
    wheel.write_bytes(b"offline-wheel-payload")
    expected_sha = compute_sha256(wheel)
    ok, errs = verify_local_asset_checksums(tmp_path, {wheel.name: expected_sha})
    assert ok is True
    assert errs == ()

    manifest = OfflineAssetManifest(
        wheels_present=True,
        models_verified=True,
        offline_env_enforced=True,
        external_network_calls=0,
        security_gate_passed=True,
        scenarios_passed=30,
        scenarios_total=30,
        rollback_tag="v1.0.0-stable",
    )
    rc = evaluate_release_candidate(release_id="rc-v2-01", version="2.0.0", assets=manifest)
    assert rc.approved_for_release is True
    assert rc.offline_ready is True
    assert rc.security_ready is True
    assert rc.rollback_ready is True
    assert rc.scenarios_complete is True
    assert rc.blocking_reasons == ()


def test_v2_t_f11_16_02_missing_asset_external_network_or_security_fail_blocks_release(
    tmp_path: Path,
) -> None:
    """V2-T-F11.16-02: Missing local asset, external HTTP calls, or security failure blocks release."""
    ok, errs = verify_local_asset_checksums(tmp_path, {"missing.whl": "0" * 64})
    assert ok is False
    assert len(errs) == 1

    bad_manifest = OfflineAssetManifest(
        wheels_present=False,
        models_verified=True,
        offline_env_enforced=True,
        external_network_calls=2,
        security_gate_passed=False,
        scenarios_passed=29,
        scenarios_total=30,
        rollback_tag="v1.0.0-stable",
    )
    rc = evaluate_release_candidate(release_id="rc-bad", version="2.0.0", assets=bad_manifest)
    assert rc.approved_for_release is False
    assert rc.offline_ready is False
    assert rc.security_ready is False
    assert len(rc.blocking_reasons) >= 4
