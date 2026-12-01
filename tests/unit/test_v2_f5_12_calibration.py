"""Tests for V2/F5.12 confidence calibration on dev/calibration only & unknown fallback."""

from __future__ import annotations

import pytest

from backend.core.errors import ConfigError
from backend.orchestration import LogisticCalibratorParams, calibrate_runtime_confidence
from benchmarks.calibration import CalibrationSample, fit_logistic_calibration
from benchmarks.splits import SplitLeakageError, SplitRole


def test_v2_t_f5_12_01_fits_on_dev_fixture_and_calibrates_runtime_score() -> None:
    """V2-T-F5.12-01: Calibrator fits logistic curve on DEV fixture with Brier/ECE and calibrates."""
    samples = [
        CalibrationSample(sample_id="d1", split=SplitRole.DEV, raw_verifier_score=0.95, correct=True),
        CalibrationSample(sample_id="d2", split=SplitRole.DEV, raw_verifier_score=0.85, correct=True),
        CalibrationSample(sample_id="d3", split=SplitRole.DEV, raw_verifier_score=0.25, correct=False),
        CalibrationSample(sample_id="d4", split=SplitRole.DEV, raw_verifier_score=0.15, correct=False),
    ]
    metrics = fit_logistic_calibration(samples, fit_split=SplitRole.DEV)
    assert 0.0 <= metrics.brier_score <= 0.25
    assert 0.0 <= metrics.ece <= 1.0

    params = LogisticCalibratorParams(
        fit_split=metrics.fit_split.value,
        slope=metrics.slope,
        intercept=metrics.intercept,
        brier_score=metrics.brier_score,
        ece=metrics.ece,
    )
    conf_hi = calibrate_runtime_confidence(0.95, calibrator=params, llm_claimed_confidence=0.01)
    conf_lo = calibrate_runtime_confidence(0.15, calibrator=params, llm_claimed_confidence=0.99)
    assert conf_hi.is_unknown is False
    assert conf_hi.calibrated_score is not None and conf_lo.calibrated_score is not None
    assert conf_hi.calibrated_score > conf_lo.calibrated_score


def test_v2_t_f5_12_02_rejects_holdout_fit_and_ignores_llm_self_claim() -> None:
    """V2-T-F5.12-02: Fitting on holdout fails; missing calibrator returns unknown ignoring LLM claim."""
    samples = [
        CalibrationSample(sample_id="h1", split=SplitRole.HOLDOUT, raw_verifier_score=0.9, correct=True),
    ]
    with pytest.raises(SplitLeakageError):
        fit_logistic_calibration(samples, fit_split=SplitRole.HOLDOUT)

    fallback = calibrate_runtime_confidence(0.8, calibrator=None, llm_claimed_confidence=0.99)
    assert fallback.is_unknown is True
    assert fallback.calibrated_score is None
    assert fallback.llm_self_report_ignored is True

    holdout_params = LogisticCalibratorParams(
        fit_split="holdout",
        slope=1.0,
        intercept=0.0,
        brier_score=0.1,
        ece=0.1,
    )
    with pytest.raises(ConfigError):
        calibrate_runtime_confidence(0.8, calibrator=holdout_params)
