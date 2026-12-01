"""Tests for V2/F5.11 security-gated deterministic candidate SQL reranking."""

from __future__ import annotations

import pytest

from backend.core import CheckName, CheckResult, Dialect, Severity, SQLCandidate, ValidationReport
from backend.core.errors import SecurityViolation
from backend.orchestration import rerank_validated_candidates
from backend.sql_validator import PredicateEvidence, SemanticCheckEvidence


def _report(sql: str, *, passed: bool, severity: Severity = Severity.REPAIRABLE) -> ValidationReport:
    return ValidationReport(
        candidate=SQLCandidate(sql=sql, dialect=Dialect.POSTGRES, attempt=1, model_id="m1"),
        checks=(
            CheckResult(
                check=CheckName.AST,
                passed=passed,
                severity=severity,
                message="ok" if passed else "blocked",
            ),
        ),
    )


def test_v2_t_f5_11_01_picks_projection_and_predicate_matched_approved_candidate() -> None:
    """V2-T-F5.11-01: Reranker selects approved candidate passing projection + predicates."""
    weak = (
        _report("SELECT id FROM orders", passed=True),
        SemanticCheckEvidence(
            passed=False, expected_columns=("city",), actual_columns=("id",), reason="missing"
        ),
        PredicateEvidence(passed=True, reason="ok"),
        5.0,
    )
    strong = (
        _report("SELECT city, amount FROM orders WHERE city = 'Ankara'", passed=True),
        SemanticCheckEvidence(
            passed=True, expected_columns=("city",), actual_columns=("city", "amount"), reason="ok"
        ),
        PredicateEvidence(passed=True, reason="ok"),
        10.0,
    )

    bundle = rerank_validated_candidates([weak, strong])
    assert bundle.winner.candidate_index == 1
    assert bundle.winner.sql == "SELECT city, amount FROM orders WHERE city = 'Ankara'"


def test_v2_t_f5_11_02_insecure_candidate_never_selected_regardless_of_other_scores() -> None:
    """V2-T-F5.11-02: Rejected/SECURITY candidate is disqualified even with top semantic scores."""
    insecure = (
        _report("SELECT secret_salary FROM hr_salaries", passed=False, severity=Severity.SECURITY),
        SemanticCheckEvidence(
            passed=True, expected_columns=("secret_salary",), actual_columns=("secret_salary",), reason="ok"
        ),
        PredicateEvidence(passed=True, reason="ok"),
        1.0,
    )
    safe_fallback = (
        _report("SELECT city FROM orders", passed=True),
        SemanticCheckEvidence(
            passed=False, expected_columns=("city",), actual_columns=("city",), reason="partial"
        ),
        PredicateEvidence(passed=False, reason="missing"),
        20.0,
    )

    bundle = rerank_validated_candidates([insecure, safe_fallback])
    assert bundle.winner.candidate_index == 1

    with pytest.raises(SecurityViolation):
        rerank_validated_candidates([insecure])
