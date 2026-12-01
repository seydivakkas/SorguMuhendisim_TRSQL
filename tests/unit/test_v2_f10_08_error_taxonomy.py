"""Tests for V2/F10.08 error taxonomy preservation, gold ambiguity separation, and Cohen's kappa."""

from __future__ import annotations

import pytest

from benchmarks.error_taxonomy import (
    ErrorAnnotation,
    compute_cohens_kappa,
    summarize_error_taxonomy,
)


def test_v2_t_f10_08_01_preserves_70_historical_failure_labels() -> None:
    """V2-T-F10.08-01: Historical 70-sample error distribution is preserved."""
    annotations: list[ErrorAnnotation] = []
    for i in range(32):
        annotations.append(
            ErrorAnnotation(
                example_id=f"d7-proj-{i}",
                primary_category="PROJECTION",
                labels=("PROJECTION",),
                reviewer_a="PROJECTION",
                reviewer_b="PROJECTION",
            )
        )
    for i in range(15):
        annotations.append(
            ErrorAnnotation(
                example_id=f"d7-logic-{i}",
                primary_category="LOGIC",
                labels=("LOGIC",),
                reviewer_a="LOGIC",
                reviewer_b="LOGIC",
            )
        )
    for i in range(23):
        annotations.append(
            ErrorAnnotation(
                example_id=f"d7-join-{i}",
                primary_category="JOIN",
                labels=("JOIN", "SCHEMA_LINKING"),
                reviewer_a="JOIN",
                reviewer_b="JOIN" if i < 20 else "SCHEMA_LINKING",
            )
        )

    summary = summarize_error_taxonomy(annotations)
    assert summary.total_annotations == 70
    assert summary.model_error_count == 70
    assert summary.counts_by_category["PROJECTION"] == 32
    assert summary.counts_by_category["LOGIC"] == 15
    assert summary.counts_by_category["JOIN"] == 23
    assert summary.cohens_kappa is not None
    assert summary.cohens_kappa > 0.9


def test_v2_t_f10_08_02_gold_ambiguity_not_forced_as_model_error() -> None:
    """V2-T-F10.08-02: Alternative valid gold interpretations stay in gold_ambiguity_count."""
    annotations = (
        ErrorAnnotation(
            example_id="ex-1",
            primary_category="PROJECTION",
            labels=("PROJECTION",),
            gold_ambiguity=False,
        ),
        ErrorAnnotation(
            example_id="ex-2",
            primary_category="GOLD_AMBIGUITY",
            labels=("GOLD_AMBIGUITY",),
            gold_ambiguity=True,
            gold_alternative_valid=True,
        ),
        ErrorAnnotation(
            example_id="ex-3",
            primary_category="TEMPORAL",
            labels=("TEMPORAL",),
            gold_alternative_valid=True,
        ),
    )
    summary = summarize_error_taxonomy(annotations)
    assert summary.total_annotations == 3
    assert summary.model_error_count == 1
    assert summary.gold_ambiguity_count == 2
    assert compute_cohens_kappa(("A", "B"), ("A", "A")) == pytest.approx(0.0)
