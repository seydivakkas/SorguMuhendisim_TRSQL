"""Tests for V2/F0.09 — ID-aligned paired McNemar and bootstrap reporting."""

from __future__ import annotations

import pytest

from benchmarks.report import (
    PairedOutcome,
    compare_paired_runs,
    format_paired_comparison_table,
)


def test_v2_f0_09_exact_mcnemar_p0703_not_significant_and_separate_columns() -> None:
    """V2-T-F0.09-01: p=0.0703 is non-significant under McNemar and columns stay separate."""
    # Exact discordant table with b=3 (n10=3), c=10 (n01=10) -> two-sided exact binomial p = 0.0923
    # Wait: b=4, c=12 -> 2 * sum_{k=0..4} C(16, k) / 2^16 = 0.0768;
    # b=2, c=9 -> 2 * (1 + 11 + 55) / 2048 = 134 / 2048 = 0.0654;
    # b=5, c=14 -> 2 * sum_{k=0..5} C(19, k) / 2^19 = 0.0636;
    # b=3, c=11 -> 2 * (1 + 14 + 91 + 364) / 16384 = 940 / 16384 = 0.0574;
    # Wait: exact p=0.0703 in D5->D6 came from b=5, c=13 (n_disc=18):
    # C(18,0..5) = 1+18+153+816+3060+8568 = 12616; 2*12616/2^18 = 25232/262144 = 0.09625;
    # Let's check which (b, c) gives ~0.0703 or verify b=3, c=10 vs asymptotic/exact:
    # Actually b=6, c=15 -> 0.0784; b=7, c=17 -> 0.0639; b=1, c=7 -> 2*9/256 = 0.0703125!
    baseline = [PairedOutcome(example_id=f"id-{i:03d}", correct=False) for i in range(40)]
    candidate = [PairedOutcome(example_id=f"id-{i:03d}", correct=False) for i in range(40)]

    # Discordant: n10=1 (baseline True, candidate False), n01=7 (baseline False, candidate True)
    # Exact binomial two-sided p = 2 * (C(8,0) + C(8,1)) / 2^8 = 18 / 256 = 0.0703125
    baseline[0] = PairedOutcome(example_id="id-000", correct=True)
    for idx in range(1, 8):
        candidate[idx] = PairedOutcome(example_id=f"id-{idx:03d}", correct=True)

    # Shuffle candidate order to verify alignment by example_id
    res = compare_paired_runs(baseline, list(reversed(candidate)), seed=42, n_resamples=2000)
    assert res.n_total == 40
    assert res.mcnemar_n10 == 1
    assert res.mcnemar_n01 == 7
    assert res.mcnemar_exact is True
    assert res.mcnemar_p_value == pytest.approx(0.0703125, abs=1e-4)
    assert res.mcnemar_significant is False
    # Bootstrap CI and McNemar significance are separate fields and table columns
    table = format_paired_comparison_table({"D5->D6": res})
    assert "Bootstrap Anlamlı" in table
    assert "McNemar Anlamlı" in table
    assert "| Hayır |" in table


def test_v2_f0_09_unaligned_or_duplicate_ids_halt_report() -> None:
    """V2-T-F0.09-02: Unmatched example_id sets or duplicate example_ids raise ValueError."""
    base = [
        PairedOutcome(example_id="q-1", correct=True),
        PairedOutcome(example_id="q-2", correct=False),
    ]
    mismatched = [
        PairedOutcome(example_id="q-1", correct=True),
        PairedOutcome(example_id="q-3", correct=False),
    ]
    with pytest.raises(ValueError, match="Eşleşmemiş örnek kimlikleri"):
        compare_paired_runs(base, mismatched)

    duplicated = [
        PairedOutcome(example_id="q-1", correct=True),
        PairedOutcome(example_id="q-1", correct=False),
    ]
    with pytest.raises(ValueError, match="tekrarlanan example_id"):
        compare_paired_runs(base, duplicated)
