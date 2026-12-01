"""Tests for V2/F3.12 calibrated abstention, security precedence, and selective metrics."""

from __future__ import annotations

import pytest

from backend.core import (
    CheckName,
    CheckResult,
    Dialect,
    OutcomeStatus,
    Severity,
    SQLCandidate,
    ValidationReport,
)
from backend.orchestration import (
    CalibratedConfidence,
    SelectivePredictionRecord,
    compute_selective_metrics,
    decide_answer_or_abstain,
)


def _approved_report() -> ValidationReport:
    cand = SQLCandidate(
        sql='SELECT SUM("amount") FROM "orders"', dialect=Dialect.POSTGRES, model_id="m", attempt=1
    )
    return ValidationReport(
        candidate=cand,
        checks=(CheckResult(check=CheckName.SYNTAX, passed=True, severity=Severity.INFO),),
    )


def _security_rejected_report() -> ValidationReport:
    cand = SQLCandidate(sql="DROP TABLE orders", dialect=Dialect.POSTGRES, model_id="m", attempt=1)
    return ValidationReport(
        candidate=cand,
        checks=(
            CheckResult(
                check=CheckName.INJECTION,
                passed=False,
                severity=Severity.SECURITY,
                message="Yasaklı komut",
            ),
        ),
    )


def test_v2_t_f3_12_01_ambiguous_kpi_triggers_clarification() -> None:
    """V2-T-F3.12-01: Ambiguous KPI clarification takes precedence over confident answer."""
    high_conf = CalibratedConfidence(
        calibrated_score=0.92,
        is_unknown=False,
        llm_self_report_ignored=True,
        reason="ok",
    )
    decision = decide_answer_or_abstain(
        validation_report=_approved_report(),
        confidence=high_conf,
        ambiguities=("'Net satış' mı yoksa 'brüt satış' mı kastediliyor?",),
    )
    assert decision.action == "CLARIFY"
    assert decision.outcome_status is OutcomeStatus.NEEDS_CLARIFICATION
    assert decision.should_answer is False
    assert decision.clarification_prompt is not None


def test_v2_t_f3_12_02_unsafe_sql_rejected_without_retry_and_no_false_certainty() -> None:
    """V2-T-F3.12-02: Security violation rejects without retry; unknown confidence abstains."""
    high_conf = CalibratedConfidence(
        calibrated_score=0.95,
        is_unknown=False,
        llm_self_report_ignored=True,
        reason="ok",
    )
    sec_decision = decide_answer_or_abstain(
        validation_report=_security_rejected_report(),
        confidence=high_conf,
    )
    assert sec_decision.action == "REJECTED"
    assert sec_decision.outcome_status is OutcomeStatus.REJECTED
    assert sec_decision.should_answer is False
    assert sec_decision.allow_retry is False

    unknown_conf = CalibratedConfidence(
        calibrated_score=None,
        is_unknown=True,
        llm_self_report_ignored=True,
        reason="unknown",
    )
    abstain_decision = decide_answer_or_abstain(
        validation_report=_approved_report(),
        confidence=unknown_conf,
    )
    assert abstain_decision.action == "CLARIFY"
    assert abstain_decision.should_answer is False


def test_v2_x_06_coverage_and_silent_wrong_denominators() -> None:
    """V2-X-06: Verify coverage, selective_risk, and silent_wrong_sql_rate denominators."""
    records = (
        SelectivePredictionRecord(
            gold_answerable=True,
            gold_requires_abstention=False,
            pred_status=OutcomeStatus.ANSWERED,
            pred_correct=True,
        ),
        SelectivePredictionRecord(
            gold_answerable=True,
            gold_requires_abstention=False,
            pred_status=OutcomeStatus.ANSWERED,
            pred_correct=False,
        ),
        SelectivePredictionRecord(
            gold_answerable=False,
            gold_requires_abstention=True,
            pred_status=OutcomeStatus.ANSWERED,
            pred_correct=False,
        ),
        SelectivePredictionRecord(
            gold_answerable=False,
            gold_requires_abstention=True,
            pred_status=OutcomeStatus.NEEDS_CLARIFICATION,
            pred_correct=False,
        ),
    )
    metrics = compute_selective_metrics(records)
    assert metrics.total == 4
    assert metrics.answered_count == 3
    assert metrics.abstain_gold_count == 2
    assert metrics.coverage == pytest.approx(3 / 4)
    assert metrics.selective_risk == pytest.approx(2 / 3)
    assert metrics.silent_wrong_sql_rate == pytest.approx(1 / 2)
