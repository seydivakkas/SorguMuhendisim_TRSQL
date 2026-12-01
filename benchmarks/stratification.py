"""Stratified benchmark reporting by difficulty and intent with Wilson CIs (V2/F10.07)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DifficultyTier(StrEnum):
    """Fixed SQL benchmark difficulty tiers."""

    SIMPLE = "simple"
    MODERATE = "moderate"
    CHALLENGING = "challenging"
    EXTRA_HARD = "extra_hard"


class StratifiedExample(BaseModel):
    """Single evaluated example annotated with fixed difficulty and intent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    example_id: str = Field(min_length=1)
    difficulty: DifficultyTier
    intent: str = Field(min_length=1)
    correct: bool | None = None


class StratumMetrics(BaseModel):
    """Metrics for one difficulty or intent stratum; empty strata report None (never 0%)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    stratum: str
    n_total: int = Field(ge=0)
    n_evaluated: int = Field(ge=0)
    n_correct: int = Field(ge=0)
    accuracy: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None


class StratificationReport(BaseModel):
    """Complete stratified report verifying totals consistency across difficulty and intent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_examples: int = Field(ge=0)
    total_evaluated: int = Field(ge=0)
    total_correct: int = Field(ge=0)
    micro_accuracy: float | None = None
    macro_accuracy: float | None = None
    by_difficulty: tuple[StratumMetrics, ...]
    by_intent: tuple[StratumMetrics, ...]


def _wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return round(max(0.0, center - margin), 6), round(min(1.0, center + margin), 6)


def _summarize_group(label: str, items: Sequence[StratifiedExample]) -> StratumMetrics:
    evaluated = [item for item in items if item.correct is not None]
    n_eval = len(evaluated)
    n_corr = sum(1 for item in evaluated if item.correct is True)
    if n_eval == 0:
        return StratumMetrics(
            stratum=label,
            n_total=len(items),
            n_evaluated=0,
            n_correct=0,
            accuracy=None,
            ci_low=None,
            ci_high=None,
        )
    acc = round(n_corr / n_eval, 6)
    lo, hi = _wilson_ci(n_corr, n_eval)
    return StratumMetrics(
        stratum=label,
        n_total=len(items),
        n_evaluated=n_eval,
        n_correct=n_corr,
        accuracy=acc,
        ci_low=lo,
        ci_high=hi,
    )


def compute_stratified_metrics(
    records: Sequence[StratifiedExample],
    *,
    expected_difficulties: Sequence[DifficultyTier] = (
        DifficultyTier.SIMPLE,
        DifficultyTier.MODERATE,
        DifficultyTier.CHALLENGING,
        DifficultyTier.EXTRA_HARD,
    ),
) -> StratificationReport:
    """Compute micro/macro accuracy and per-stratum Wilson CIs; empty strata stay None."""
    if not records:
        raise ValueError("Kırılım raporu için en az bir örnek gereklidir.")

    diff_buckets: dict[str, list[StratifiedExample]] = {d.value: [] for d in expected_difficulties}
    intent_buckets: dict[str, list[StratifiedExample]] = {}
    for rec in records:
        diff_buckets.setdefault(rec.difficulty.value, []).append(rec)
        intent_buckets.setdefault(rec.intent.lower(), []).append(rec)

    diff_stats = tuple(_summarize_group(label, diff_buckets[label]) for label in diff_buckets)
    intent_stats = tuple(_summarize_group(label, intent_buckets[label]) for label in sorted(intent_buckets))

    total_examples = len(records)
    evaluated_all = [r for r in records if r.correct is not None]
    total_eval = len(evaluated_all)
    total_correct = sum(1 for r in evaluated_all if r.correct is True)

    micro = round(total_correct / total_eval, 6) if total_eval > 0 else None
    non_empty_accs = [s.accuracy for s in diff_stats if s.accuracy is not None]
    macro = round(sum(non_empty_accs) / len(non_empty_accs), 6) if non_empty_accs else None

    return StratificationReport(
        total_examples=total_examples,
        total_evaluated=total_eval,
        total_correct=total_correct,
        micro_accuracy=micro,
        macro_accuracy=macro,
        by_difficulty=diff_stats,
        by_intent=intent_stats,
    )


__all__ = [
    "DifficultyTier",
    "StratificationReport",
    "StratifiedExample",
    "StratumMetrics",
    "compute_stratified_metrics",
]
