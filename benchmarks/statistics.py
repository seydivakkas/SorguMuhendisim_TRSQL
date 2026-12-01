"""Paired statistical comparison with Holm-Bonferroni multiple-test correction (V2/F10.06)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.report import PairedComparison, PairedOutcome, compare_paired_runs


class HolmAdjustedComparison(BaseModel):
    """Single paired comparison augmented with Holm-Bonferroni adjusted significance."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str = Field(min_length=1)
    comparison: PairedComparison
    raw_p_value: float = Field(ge=0.0, le=1.0)
    adjusted_p_value: float = Field(ge=0.0, le=1.0)
    holm_threshold: float = Field(gt=0.0, le=1.0)
    holm_significant: bool


class StatisticalReport(BaseModel):
    """Multi-comparison statistical report locked to a single dataset SHA-256."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    alpha: float = Field(gt=0.0, lt=1.0)
    confidence: float = Field(gt=0.0, lt=1.0)
    seed: int = Field(ge=0)
    comparisons: tuple[HolmAdjustedComparison, ...]


def holm_bonferroni(
    p_values: Sequence[float],
    *,
    alpha: float = 0.05,
) -> tuple[tuple[float, float, bool], ...]:
    """Apply step-down Holm-Bonferroni correction.

    Returns ``(adjusted_p, threshold, significant)`` per input index.
    """
    if not p_values:
        raise ValueError("Holm düzeltmesi için en az bir p değeri gerekir.")
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha 0 ile 1 arasında olmalıdır.")

    m = len(p_values)
    for p in p_values:
        if not (0.0 <= p <= 1.0):
            raise ValueError(f"Geçersiz p değeri: {p}")

    indexed = sorted(enumerate(p_values), key=lambda pair: (pair[1], pair[0]))
    results: list[tuple[float, float, bool]] = [(1.0, alpha, False)] * m

    running_max = 0.0
    still_significant = True
    for rank_zero, (orig_idx, raw_p) in enumerate(indexed):
        factor = m - rank_zero
        threshold = alpha / factor
        adj = min(1.0, max(running_max, raw_p * factor))
        running_max = adj
        if still_significant and raw_p <= threshold:
            sig = True
        else:
            still_significant = False
            sig = False
        results[orig_idx] = (adj, threshold, sig)

    return tuple(results)


def build_statistical_report(
    *,
    baseline_dataset_hash: str,
    baseline_outcomes: Sequence[PairedOutcome],
    candidates: Mapping[str, tuple[str, Sequence[PairedOutcome]]],
    alpha: float = 0.05,
    confidence: float = 0.95,
    n_resamples: int = 10_000,
    seed: int = 42,
    exact_mcnemar: bool | None = True,
) -> StatisticalReport:
    """Compare multiple candidate runs against a single baseline with Holm correction."""
    if not candidates:
        raise ValueError("Karşılaştırma için en az bir aday koşusu gerekir.")

    labels = list(candidates.keys())
    paired_results: list[PairedComparison] = []
    for label in labels:
        cand_hash, cand_outcomes = candidates[label]
        if cand_hash != baseline_dataset_hash:
            raise ValueError(
                f"Veri kümesi hash uyuşmazlığı ({label}): beklenen {baseline_dataset_hash}, gelen {cand_hash}"
            )
        paired_results.append(
            compare_paired_runs(
                baseline_outcomes,
                cand_outcomes,
                alpha=alpha,
                confidence=confidence,
                n_resamples=n_resamples,
                seed=seed,
                exact_mcnemar=exact_mcnemar,
            )
        )

    raw_ps = [res.mcnemar_p_value for res in paired_results]
    adjusted = holm_bonferroni(raw_ps, alpha=alpha)

    items = tuple(
        HolmAdjustedComparison(
            label=label,
            comparison=paired,
            raw_p_value=paired.mcnemar_p_value,
            adjusted_p_value=adj_p,
            holm_threshold=thresh,
            holm_significant=sig,
        )
        for label, paired, (adj_p, thresh, sig) in zip(labels, paired_results, adjusted, strict=True)
    )
    return StatisticalReport(
        dataset_hash=baseline_dataset_hash,
        alpha=alpha,
        confidence=confidence,
        seed=seed,
        comparisons=items,
    )


__all__ = [
    "HolmAdjustedComparison",
    "StatisticalReport",
    "build_statistical_report",
    "holm_bonferroni",
]
