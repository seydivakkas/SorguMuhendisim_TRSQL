"""Calibrated abstention, security-first rejection, and selective prediction metrics (V2/F3.12)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import Contract, OutcomeStatus, Verdict
from backend.core.contracts import ValidationReport
from backend.orchestration.confidence import CalibratedConfidence
from backend.result_engine import ResultCheck
from backend.sql_validator import EquivalenceVerdict

AbstentionAction = Literal["ANSWER", "CLARIFY", "UNSUPPORTED", "REJECTED"]


class AnswerDecision(Contract):
    """Final orchestration decision before surfacing any SQL result to the user."""

    action: AbstentionAction
    outcome_status: OutcomeStatus
    should_answer: bool
    allow_retry: bool
    calibrated_score: float | None = Field(default=None, ge=0.0, le=1.0)
    clarification_prompt: str | None = None
    reason: str


class SelectivePredictionRecord(Contract):
    """Evaluation item recording decision vs. gold answerability and correctness."""

    gold_answerable: bool
    gold_requires_abstention: bool
    pred_status: OutcomeStatus
    pred_correct: bool = False


class SelectiveMetrics(Contract):
    """Verified denominators for selective coverage, selective risk, and silent-wrong-SQL rate."""

    total: int = Field(ge=0)
    answered_count: int = Field(ge=0)
    abstain_gold_count: int = Field(ge=0)
    coverage: float = Field(ge=0.0, le=1.0)
    selective_risk: float = Field(ge=0.0, le=1.0)
    silent_wrong_sql_rate: float = Field(ge=0.0, le=1.0)


def decide_answer_or_abstain(
    *,
    validation_report: ValidationReport | None,
    confidence: CalibratedConfidence,
    result_check: ResultCheck | None = None,
    equivalence: EquivalenceVerdict | None = None,
    ambiguities: tuple[str, ...] = (),
    unsupported_reason: str | None = None,
    min_confidence_threshold: float = 0.70,
    security_flagged: bool = False,
) -> AnswerDecision:
    """Enforce security-first rejection, ambiguity clarification, and calibrated abstention."""
    # 1. Security violations NEVER retry and NEVER fall through to ANSWER/CLARIFY.
    if security_flagged or (validation_report is not None and validation_report.verdict is Verdict.REJECTED):
        return AnswerDecision(
            action="REJECTED",
            outcome_status=OutcomeStatus.REJECTED,
            should_answer=False,
            allow_retry=False,
            calibrated_score=0.0,
            clarification_prompt=None,
            reason="Güvenlik politikası ihlali nedeniyle sorgu reddedildi ve yeniden denenmeyecek.",
        )

    # 2. Ambiguous KPI / schema / temporal resolution asks deterministic clarification.
    if ambiguities:
        return AnswerDecision(
            action="CLARIFY",
            outcome_status=OutcomeStatus.NEEDS_CLARIFICATION,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt=" ".join(ambiguities),
            reason="Belirsiz KPI veya şema kapsamı için kullanıcı netleştirmesi gerekiyor.",
        )

    # 3. Unapproved validation report cannot return a confident answer.
    if validation_report is None or validation_report.verdict is not Verdict.APPROVED:
        return AnswerDecision(
            action="UNSUPPORTED",
            outcome_status=OutcomeStatus.RETRY_BUDGET_EXHAUSTED,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt=None,
            reason="SQL doğrulama kapısından onay alınamadığı için sonuç üretilmedi.",
        )

    # 4. Result plausibility / equivalence contradiction / explicit unsupported signal.
    if unsupported_reason:
        return AnswerDecision(
            action="UNSUPPORTED",
            outcome_status=OutcomeStatus.REJECTED,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt=None,
            reason=unsupported_reason,
        )

    if result_check is not None and not result_check.passed:
        return AnswerDecision(
            action="UNSUPPORTED",
            outcome_status=OutcomeStatus.ERROR,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt=None,
            reason=f"Sonuç tutarlılık denetimi başarısız: {result_check.reason}",
        )

    if equivalence is not None and equivalence.status == "DIFFERENT":
        return AnswerDecision(
            action="CLARIFY",
            outcome_status=OutcomeStatus.NEEDS_CLARIFICATION,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt="Aday sorgular arasında anlamsal fark tespit edildi; kapsamı netleştirin.",
            reason="Eşdeğerlik denetimi adaylar arasında DIFFERENT tespit etti.",
        )

    # 5. Calibrated confidence abstention (unknown calibration or below threshold -> no false certainty).
    if confidence.is_unknown or confidence.calibrated_score is None:
        return AnswerDecision(
            action="CLARIFY",
            outcome_status=OutcomeStatus.NEEDS_CLARIFICATION,
            should_answer=False,
            allow_retry=False,
            calibrated_score=None,
            clarification_prompt="Güven kalibrasyonu doğrulanamadı; sorgu kapsamını netleştirin.",
            reason="Kalibrasyon skoru bilinmiyor; yanlış kesinlik yerine çekinme uygulandı.",
        )

    if confidence.calibrated_score < min_confidence_threshold:
        return AnswerDecision(
            action="CLARIFY",
            outcome_status=OutcomeStatus.NEEDS_CLARIFICATION,
            should_answer=False,
            allow_retry=False,
            calibrated_score=confidence.calibrated_score,
            clarification_prompt="Doğrulama güveni eşik değerin altında; soruyu daha açık ifade edin.",
            reason=(
                f"Kalibre edilmiş güven ({confidence.calibrated_score:.3f}) "
                f"eşik değerin ({min_confidence_threshold:.3f}) altında."
            ),
        )

    return AnswerDecision(
        action="ANSWER",
        outcome_status=OutcomeStatus.ANSWERED,
        should_answer=True,
        allow_retry=False,
        calibrated_score=confidence.calibrated_score,
        clarification_prompt=None,
        reason="Tüm güvenlik, doğrulama, sonuç tutarlılığı ve güven eşiği kontrolleri geçti.",
    )


def compute_selective_metrics(records: Sequence[SelectivePredictionRecord]) -> SelectiveMetrics:
    """Compute coverage (=answered/N), selective risk (=wrong_answered/answered), and silent-wrong-SQL."""
    total = len(records)
    if total == 0:
        return SelectiveMetrics(
            total=0,
            answered_count=0,
            abstain_gold_count=0,
            coverage=0.0,
            selective_risk=0.0,
            silent_wrong_sql_rate=0.0,
        )

    answered = 0
    wrong_answered = 0
    abstain_gold = 0
    silent_wrong = 0

    for rec in records:
        is_answered = rec.pred_status is OutcomeStatus.ANSWERED
        if is_answered:
            answered += 1
            if not rec.pred_correct:
                wrong_answered += 1
        if rec.gold_requires_abstention or not rec.gold_answerable:
            abstain_gold += 1
            if is_answered:
                silent_wrong += 1

    return SelectiveMetrics(
        total=total,
        answered_count=answered,
        abstain_gold_count=abstain_gold,
        coverage=round(answered / total, 6),
        selective_risk=round(wrong_answered / answered, 6) if answered else 0.0,
        silent_wrong_sql_rate=round(silent_wrong / abstain_gold, 6) if abstain_gold else 0.0,
    )


__all__ = [
    "AbstentionAction",
    "AnswerDecision",
    "SelectiveMetrics",
    "SelectivePredictionRecord",
    "compute_selective_metrics",
    "decide_answer_or_abstain",
]
