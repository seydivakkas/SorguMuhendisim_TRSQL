"""Tests for V2/F10.02 BIRDTurk eval-only 1,534 validation and NC license guard."""

from __future__ import annotations

import pytest

from backend.core import AuthorizationError
from experiments.v2.birdturk import BIRDTURK_EXPECTED_COUNT, validate_birdturk_run


def test_v2_t_f10_02_01_full_eval_only_birdturk_1534_succeeds() -> None:
    """V2-T-F10.02-01: Eval-only 1,534 BIRDTurk run verifies count, CC-BY-NC-SA license, and breakdown."""
    ids = tuple(f"bird-{i:04d}" for i in range(BIRDTURK_EXPECTED_COUNT))
    run = validate_birdturk_run(
        run_id="run-v2-bird-01",
        profile_name="V2-B2",
        example_ids=ids,
        ex_correct=920,
        for_training=False,
        commercial_use=False,
        difficulty_counts={"simple": 600, "moderate": 634, "challenging": 300},
    )
    assert run.is_full_dataset is True
    assert run.evaluated_count == 1534
    assert run.eval_only is True
    assert run.commercial_use is False
    assert run.license_name == "cc-by-nc-sa-4.0"


def test_v2_t_f10_02_02_training_or_unlicensed_commercial_eval_rejected() -> None:
    """V2-T-F10.02-02: Training mix or commercial use without grant raises AuthorizationError."""
    ids = tuple(f"bird-{i:04d}" for i in range(BIRDTURK_EXPECTED_COUNT))

    with pytest.raises(AuthorizationError):
        validate_birdturk_run(
            run_id="run-train",
            profile_name="V2-B2",
            example_ids=ids,
            ex_correct=900,
            for_training=True,
        )

    with pytest.raises(AuthorizationError):
        validate_birdturk_run(
            run_id="run-comm",
            profile_name="V2-B2",
            example_ids=ids,
            ex_correct=900,
            commercial_use=True,
            commercial_license_grant=None,
        )
