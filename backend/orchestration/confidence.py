"""Runtime confidence calibration mapping verifier features (ignoring LLM self-reports) (V2/F5.12)."""

from __future__ import annotations

import math

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class LogisticCalibratorParams(Contract):
    """Artifact parameters fitted exclusively on non-holdout dev/calibration data."""

    fit_split: str = Field(min_length=1)
    slope: float
    intercept: float
    brier_score: float = Field(ge=0.0, le=1.0)
    ece: float = Field(ge=0.0, le=1.0)


class CalibratedConfidence(Contract):
    """Calibrated runtime probability or explicit fallback unknown."""

    calibrated_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_unknown: bool
    fit_split: str | None = None
    brier_score: float | None = None
    ece: float | None = None
    llm_self_report_ignored: bool = True
    reason: str


def calibrate_runtime_confidence(
    raw_verifier_score: float,
    *,
    calibrator: LogisticCalibratorParams | None = None,
    llm_claimed_confidence: float | None = None,
) -> CalibratedConfidence:
    """Compute calibrated confidence from deterministic verifier features; ignore LLM claims."""
    del llm_claimed_confidence  # LLM self-reported confidence is never treated as calibrated evidence.

    if raw_verifier_score < 0.0 or raw_verifier_score > 1.0:
        raise ValueError("raw_verifier_score [0.0, 1.0] aralığında olmalıdır.")

    if calibrator is None:
        return CalibratedConfidence(
            calibrated_score=None,
            is_unknown=True,
            llm_self_report_ignored=True,
            reason="Kalibrasyon parametreleri mevcut değil; güven bilinmiyor (unknown).",
        )

    if calibrator.fit_split.strip().lower() == "holdout":
        raise ConfigError("Holdout üzerinde eğitilmiş kalibrasyon parametreleri kullanılamaz.")

    z = calibrator.slope * raw_verifier_score + calibrator.intercept
    clamped = max(-30.0, min(30.0, z))
    prob = round(1.0 / (1.0 + math.exp(-clamped)), 6)

    return CalibratedConfidence(
        calibrated_score=prob,
        is_unknown=False,
        fit_split=calibrator.fit_split,
        brier_score=calibrator.brier_score,
        ece=calibrator.ece,
        llm_self_report_ignored=True,
        reason="Doğrulayıcı skoru onaylı geliştirme ayrımı kalibrasyonu ile hesaplandı.",
    )


__all__ = [
    "CalibratedConfidence",
    "LogisticCalibratorParams",
    "calibrate_runtime_confidence",
]
