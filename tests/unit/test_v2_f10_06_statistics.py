"""Tests for V2/F10.06 — Paired statistics with exact McNemar and Holm-Bonferroni correction."""

from __future__ import annotations

import pytest

from benchmarks.report import PairedOutcome
from benchmarks.statistics import build_statistical_report, holm_bonferroni

_HASH_A = "a" * 64
_HASH_B = "b" * 64


def test_v2_f10_06_known_discordant_table_and_holm_adjustment() -> None:
    """V2-T-F10.06-01: Known discordant table yields exact p and Holm step-down significance."""
    # Holm step-down check: [0.005, 0.03, 0.04] at alpha=0.05 ->
    # thresholds: 0.05/3=0.01667 (0.005<= -> True), 0.05/2=0.025 (0.03> -> False, stops!)
    holm = holm_bonferroni([0.03, 0.005, 0.04], alpha=0.05)
    assert holm[1][2] is True  # 0.005 significant
    assert holm[0][2] is False  # 0.03 not significant after Holm
    assert holm[2][2] is False  # 0.04 not significant

    base = [PairedOutcome(example_id=f"ex-{i:03d}", correct=False) for i in range(40)]
    cand_strong = list(base)
    for i in range(10):
        cand_strong[i] = PairedOutcome(
            example_id=f"ex-{i:03d}", correct=True
        )  # b=0, c=10 -> p=2/1024=0.001953125

    cand_weak = list(base)
    base_copy = list(base)
    cand_weak[0] = PairedOutcome(example_id="ex-000", correct=True)  # b=0, c=1 -> p=1.0

    report = build_statistical_report(
        baseline_dataset_hash=_HASH_A,
        baseline_outcomes=base_copy,
        candidates={
            "strong": (_HASH_A, cand_strong),
            "weak": (_HASH_A, cand_weak),
        },
        alpha=0.05,
        n_resamples=1000,
        seed=42,
    )
    by_label = {item.label: item for item in report.comparisons}
    assert by_label["strong"].raw_p_value == pytest.approx(2.0 / 1024.0, abs=1e-6)
    assert by_label["strong"].holm_significant is True
    assert by_label["weak"].holm_significant is False


def test_v2_f10_06_rejects_dataset_hash_or_id_mismatch() -> None:
    """V2-T-F10.06-02: Mismatched dataset_hash or unaligned IDs prevent comparison."""
    base = [PairedOutcome(example_id="q1", correct=True), PairedOutcome(example_id="q2", correct=False)]
    cand = [PairedOutcome(example_id="q1", correct=True), PairedOutcome(example_id="q2", correct=True)]

    with pytest.raises(ValueError, match="hash uyuşmazlığı"):
        build_statistical_report(
            baseline_dataset_hash=_HASH_A,
            baseline_outcomes=base,
            candidates={"cand": (_HASH_B, cand)},
        )

    bad_ids = [PairedOutcome(example_id="q1", correct=True), PairedOutcome(example_id="q9", correct=True)]
    with pytest.raises(ValueError, match="Eşleşmemiş örnek kimlikleri"):
        build_statistical_report(
            baseline_dataset_hash=_HASH_A,
            baseline_outcomes=base,
            candidates={"cand": (_HASH_A, bad_ids)},
        )
