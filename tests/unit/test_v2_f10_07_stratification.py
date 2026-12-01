"""Tests for V2/F10.07 stratified benchmark metrics & empty-stratum handling."""

from __future__ import annotations

from benchmarks.stratification import (
    DifficultyTier,
    StratifiedExample,
    compute_stratified_metrics,
)


def test_v2_t_f10_07_01_stratum_counts_reconcile_with_totals() -> None:
    """V2-T-F10.07-01: Difficulty and intent stratum counts equal overall total_evaluated/correct."""
    records = [
        StratifiedExample(example_id="1", difficulty=DifficultyTier.SIMPLE, intent="lookup", correct=True),
        StratifiedExample(example_id="2", difficulty=DifficultyTier.SIMPLE, intent="aggregate", correct=True),
        StratifiedExample(
            example_id="3", difficulty=DifficultyTier.MODERATE, intent="aggregate", correct=False
        ),
        StratifiedExample(
            example_id="4", difficulty=DifficultyTier.CHALLENGING, intent="ranking", correct=True
        ),
        StratifiedExample(
            example_id="5", difficulty=DifficultyTier.EXTRA_HARD, intent="ranking", correct=False
        ),
    ]

    report = compute_stratified_metrics(records)
    assert report.total_examples == 5
    assert report.total_evaluated == 5
    assert report.total_correct == 3
    assert report.micro_accuracy == 0.6
    assert sum(s.n_evaluated for s in report.by_difficulty) == report.total_evaluated
    assert sum(s.n_correct for s in report.by_difficulty) == report.total_correct
    assert sum(s.n_evaluated for s in report.by_intent) == report.total_evaluated
    assert sum(s.n_correct for s in report.by_intent) == report.total_correct


def test_v2_t_f10_07_02_empty_strata_report_none_never_zero() -> None:
    """V2-T-F10.07-02: Unpopulated difficulty strata return None instead of misleading 0.0."""
    records = [
        StratifiedExample(example_id="1", difficulty=DifficultyTier.SIMPLE, intent="lookup", correct=True),
        StratifiedExample(
            example_id="2", difficulty=DifficultyTier.EXTRA_HARD, intent="ranking", correct=None
        ),
    ]

    report = compute_stratified_metrics(records)
    by_diff = {s.stratum: s for s in report.by_difficulty}
    assert by_diff["simple"].accuracy == 1.0
    assert by_diff["moderate"].n_evaluated == 0
    assert by_diff["moderate"].accuracy is None
    assert by_diff["moderate"].ci_low is None
    assert by_diff["extra_hard"].n_total == 1
    assert by_diff["extra_hard"].n_evaluated == 0
    assert by_diff["extra_hard"].accuracy is None
