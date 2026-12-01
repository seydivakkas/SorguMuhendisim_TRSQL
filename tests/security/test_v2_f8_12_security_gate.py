"""Security regression automation tests for V2/F8.12 & V2-X-04."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.regression_inventory import (
    RegressionGateError,
    detect_security_skips,
    evaluate_regression_inventory,
    load_baseline_security_ids,
    verify_regression_gate,
)

pytestmark = pytest.mark.security

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_v2_t_f8_12_01_and_v2_x_04_security_fixtures_ci_and_postgres_gates() -> None:
    """V2-T-F8.12-01 & V2-X-04: Zero skips in tests/security and CI/PG RLS+masking gates wired."""
    sec_dir = _REPO_ROOT / "tests" / "security"
    assert detect_security_skips(sec_dir) == ()

    baseline = load_baseline_security_ids(_REPO_ROOT / "docs" / "releases" / "v1-security-test-ids.txt")
    assert len(baseline) >= 166

    ci_text = (_REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "regression_inventory.py" in ci_text
    assert "pytest -m security" in ci_text
    assert "pytest -m postgres" in ci_text

    roles_sql = (_REPO_ROOT / "deployment" / "postgres" / "roles.sql").read_text(encoding="utf-8").lower()
    rls_sql = (_REPO_ROOT / "deployment" / "postgres" / "rls.sql").read_text(encoding="utf-8").lower()
    masking_sql = (_REPO_ROOT / "deployment" / "postgres" / "masking.sql").read_text(encoding="utf-8").lower()
    assert "nl2sql_reader" in roles_sql
    assert "row level security" in rls_sql
    assert "create" in masking_sql and "function" in masking_sql


def test_v2_t_f8_12_02_deleting_or_skipping_security_test_fails_gate(tmp_path: Path) -> None:
    """V2-T-F8.12-02: Removing a baseline test or marking @pytest.mark.skip triggers gate failure."""
    bad_file = tmp_path / "test_bad_skip.py"
    bad_file.write_text(
        "import pytest\n\n@pytest.mark.skip(reason='bypass')\ndef test_x():\n    pass\n",
        encoding="utf-8",
    )
    findings = detect_security_skips(tmp_path)
    assert len(findings) == 1

    baseline = ("tests/security/test_validator.py::test_drop_blocked",)
    manifest_missing = evaluate_regression_inventory(
        collected_all=(),
        collected_security=(),
        baseline_security_ids=baseline,
        skipped_security_findings=(),
        baseline_total=0,
    )
    assert manifest_missing.gate_passed is False
    with pytest.raises(RegressionGateError):
        verify_regression_gate(manifest_missing)

    manifest_skipped = evaluate_regression_inventory(
        collected_all=baseline,
        collected_security=baseline,
        baseline_security_ids=baseline,
        skipped_security_findings=findings,
        baseline_total=1,
    )
    assert manifest_skipped.gate_passed is False
    with pytest.raises(RegressionGateError):
        verify_regression_gate(manifest_skipped)
