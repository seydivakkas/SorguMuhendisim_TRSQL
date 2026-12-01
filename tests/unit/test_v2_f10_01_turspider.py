"""Tests for V2/F10.01 full TURSpider benchmark run validation (1,034 exact IDs)."""

from __future__ import annotations

import pytest

from experiments.v2.turspider import TURSPIDER_EXPECTED_COUNT, validate_turspider_run


def test_v2_t_f10_01_01_full_turspider_1034_matched_ids_succeeds() -> None:
    """V2-T-F10.01-01: Full 1,034-example run with matched V1/V2 IDs produces audited EX summary."""
    ids = tuple(f"tur-{i:04d}" for i in range(TURSPIDER_EXPECTED_COUNT))
    run = validate_turspider_run(
        run_id="run-v2-tur-01",
        profile_name="V2-B1",
        example_ids=ids,
        ex_correct=810,
        claim_full_set=True,
        matched_v1_ids=ids,
        matched_v1_run_id="d8-v1-tur",
        difficulty_counts={"easy": 300, "medium": 434, "hard": 300},
    )
    assert run.is_full_dataset is True
    assert run.evaluated_count == 1034
    assert run.ex_denominator == 1034
    assert run.ex_rate == pytest.approx(810 / 1034, abs=1e-5)


def test_v2_t_f10_01_02_pilot_50_cannot_claim_full_set_or_overwrite_d8() -> None:
    """V2-T-F10.01-02: Reporting a 50-sample pilot as full TURSpider or mutating D8 is rejected."""
    pilot_ids = tuple(f"tur-{i:04d}" for i in range(50))
    with pytest.raises(ValueError, match="1034"):
        validate_turspider_run(
            run_id="run-pilot-bad",
            profile_name="V2-B1",
            example_ids=pilot_ids,
            ex_correct=45,
            claim_full_set=True,
        )

    with pytest.raises(ValueError, match="D0-D8"):
        validate_turspider_run(
            run_id="run-overwrite",
            profile_name="D8",
            example_ids=tuple(f"tur-{i:04d}" for i in range(TURSPIDER_EXPECTED_COUNT)),
            ex_correct=800,
        )
