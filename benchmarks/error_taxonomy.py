"""Multi-label error taxonomy, gold-ambiguity separation, and dual-reviewer Cohen's kappa (V2/F10.08)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import Contract

PrimaryErrorCategory = Literal[
    "PROJECTION",
    "LOGIC",
    "SCHEMA_LINKING",
    "JOIN",
    "TEMPORAL",
    "AGGREGATION",
    "SYNTAX",
    "GOLD_AMBIGUITY",
]


class ErrorAnnotation(Contract):
    """Structured diagnostic annotation preserving primary root cause and gold ambiguity."""

    example_id: str = Field(min_length=1)
    primary_category: PrimaryErrorCategory
    labels: tuple[PrimaryErrorCategory, ...] = Field(min_length=1)
    gold_ambiguity: bool = False
    gold_alternative_valid: bool = False
    reviewer_a: str | None = None
    reviewer_b: str | None = None


class ErrorTaxonomySummary(Contract):
    """Aggregated error counts separating model failures from valid gold ambiguity."""

    total_annotations: int = Field(ge=0)
    model_error_count: int = Field(ge=0)
    gold_ambiguity_count: int = Field(ge=0)
    counts_by_category: dict[str, int]
    cohens_kappa: float | None = Field(default=None, ge=-1.0, le=1.0)


def compute_cohens_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float | None:
    """Compute exact Cohen's kappa across dual-reviewer categorical ratings."""
    if len(labels_a) != len(labels_b):
        raise ValueError("İki değerlendirici listesi aynı uzunlukta olmalıdır.")
    n = len(labels_a)
    if n == 0:
        return None
    po = sum(1 for a, b in zip(labels_a, labels_b, strict=True) if a == b) / n
    counts_a = Counter(labels_a)
    counts_b = Counter(labels_b)
    all_cats = set(counts_a) | set(counts_b)
    pe = sum((counts_a[c] / n) * (counts_b[c] / n) for c in all_cats)
    if pe >= 1.0 - 1e-12:
        return 1.0 if po >= 1.0 - 1e-12 else 0.0
    return round((po - pe) / (1.0 - pe), 6)


def summarize_error_taxonomy(annotations: Sequence[ErrorAnnotation]) -> ErrorTaxonomySummary:
    """Aggregate taxonomy labels while never counting valid gold ambiguity as a model error."""
    counts: Counter[str] = Counter()
    model_errors = 0
    gold_ambig = 0
    rev_a: list[str] = []
    rev_b: list[str] = []

    for ann in annotations:
        counts[ann.primary_category] += 1
        if ann.gold_ambiguity or ann.gold_alternative_valid or ann.primary_category == "GOLD_AMBIGUITY":
            gold_ambig += 1
        else:
            model_errors += 1
        if ann.reviewer_a is not None and ann.reviewer_b is not None:
            rev_a.append(ann.reviewer_a)
            rev_b.append(ann.reviewer_b)

    kappa = compute_cohens_kappa(rev_a, rev_b) if rev_a else None
    return ErrorTaxonomySummary(
        total_annotations=len(annotations),
        model_error_count=model_errors,
        gold_ambiguity_count=gold_ambig,
        counts_by_category=dict(sorted(counts.items())),
        cohens_kappa=kappa,
    )


__all__ = [
    "ErrorAnnotation",
    "ErrorTaxonomySummary",
    "PrimaryErrorCategory",
    "compute_cohens_kappa",
    "summarize_error_taxonomy",
]
