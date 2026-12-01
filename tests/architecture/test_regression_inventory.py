"""Architecture tests for V2/F0.10 & V2-X-01 — Regression and security inventory gate."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.regression_inventory import (
    RegressionGateError,
    build_repo_regression_inventory,
    detect_security_skips,
    evaluate_regression_inventory,
    load_baseline_security_ids,
    verify_regression_gate,
)

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f0_10_inventory_matches_v1_baseline_and_security_subset() -> None:
    """V2-T-F0.10-01 & V2-X-01: 420/166 baseline preserved, security IDs are a subset, zero skips."""
    manifest = build_repo_regression_inventory(ROOT)
    verify_regression_gate(manifest)

    assert manifest.baseline_security_count == 166
    assert manifest.total_collected >= 420
    assert manifest.security_collected >= 166
    assert manifest.missing_baseline_security_ids == ()
    assert manifest.skipped_security_findings == ()
    assert manifest.gate_passed is True


def test_v2_f0_10_fails_on_deleted_or_skipped_security_test(tmp_path: Path) -> None:
    """V2-T-F0.10-02: Removing a security test or marking it skip/xfail fails the gate."""
    baseline_ids = load_baseline_security_ids(ROOT / "docs" / "releases" / "v1-security-test-ids.txt")

    # 1. Missing security test ID fails gate
    truncated_sec = baseline_ids[:-1]
    manifest_missing = evaluate_regression_inventory(
        collected_all=list(range(420)),  # type: ignore[arg-type]
        collected_security=truncated_sec,
        baseline_security_ids=baseline_ids,
        skipped_security_findings=(),
    )
    assert manifest_missing.missing_baseline_security_ids == (baseline_ids[-1],)
    assert manifest_missing.gate_passed is False
    with pytest.raises(RegressionGateError, match="Temel güvenlik testleri eksik"):
        verify_regression_gate(manifest_missing)

    # 2. @pytest.mark.skip or @pytest.mark.xfail or pytest.skip() in tests/security fails gate
    sec_dir = tmp_path / "tests" / "security"
    sec_dir.mkdir(parents=True)
    (sec_dir / "test_bad.py").write_text(
        "import pytest\n\n"
        "@pytest.mark.skip(reason='disabled')\n"
        "def test_one():\n"
        "    assert True\n\n"
        "@pytest.mark.xfail\n"
        "def test_two():\n"
        "    assert False\n\n"
        "def test_three():\n"
        "    pytest.skip('runtime skip')\n",
        encoding="utf-8",
    )
    findings = detect_security_skips(sec_dir)
    assert len(findings) == 3

    manifest_skipped = evaluate_regression_inventory(
        collected_all=list(range(420)),  # type: ignore[arg-type]
        collected_security=baseline_ids,
        baseline_security_ids=baseline_ids,
        skipped_security_findings=findings,
    )
    assert manifest_skipped.gate_passed is False
    with pytest.raises(RegressionGateError, match="yasaklı skip/xfail"):
        verify_regression_gate(manifest_skipped)
