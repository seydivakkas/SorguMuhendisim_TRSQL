"""Platt/logistic confidence calibration with Brier & ECE on dev/calibration splits only (V2/F5.12)."""

from __future__ import annotations

import math
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.splits import SplitLeakageError, SplitRole


class CalibrationSample(BaseModel):
    """Deterministic raw-feature sample paired with binary ground-truth correctness."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sample_id: str = Field(min_length=1)
    split: SplitRole
    raw_verifier_score: float = Field(ge=0.0, le=1.0)
    correct: bool


class CalibrationMetrics(BaseModel):
    """Fitted logistic calibration parameters and out-of-sample reliability metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fit_split: SplitRole
    n_samples: int = Field(ge=1)
    slope: float
    intercept: float
    brier_score: float = Field(ge=0.0, le=1.0)
    ece: float = Field(ge=0.0, le=1.0)


def _sigmoid(z: float) -> float:
    clamped = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-clamped))


def compute_brier_and_ece(
    probs: Sequence[float],
    labels: Sequence[bool],
    *,
    n_bins: int = 10,
) -> tuple[float, float]:
    """Compute Brier score and Expected Calibration Error (ECE)."""
    if len(probs) != len(labels) or not probs:
        raise ValueError("Olasılık ve etiket listeleri boş olamaz ve eşit uzunlukta olmalıdır.")
    n = len(probs)
    brier = sum((p - (1.0 if y else 0.0)) ** 2 for p, y in zip(probs, labels, strict=True)) / n

    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        in_bin = [
            (p, 1.0 if y else 0.0)
            for p, y in zip(probs, labels, strict=True)
            if (lo <= p < hi) or (b == n_bins - 1 and p == 1.0)
        ]
        if not in_bin:
            continue
        avg_conf = sum(p for p, _ in in_bin) / len(in_bin)
        avg_acc = sum(y for _, y in in_bin) / len(in_bin)
        ece += (len(in_bin) / n) * abs(avg_acc - avg_conf)

    return round(brier, 6), round(ece, 6)


def fit_logistic_calibration(
    samples: Sequence[CalibrationSample],
    *,
    fit_split: SplitRole = SplitRole.DEV,
    epochs: int = 200,
    lr: float = 0.5,
) -> CalibrationMetrics:
    """Fit Platt logistic calibration strictly on ``DEV`` or ``CALIBRATION`` split (never ``HOLDOUT``)."""
    if fit_split is SplitRole.HOLDOUT:
        raise SplitLeakageError("Holdout verisi üzerinde kalibrasyon fit edilemez!")

    fit_items = [s for s in samples if s.split is fit_split]
    if not fit_items:
        raise ValueError(f"{fit_split.value} ayrımında kalibrasyon örneği bulunamadı.")

    w = 2.0
    b = -1.0
    n = float(len(fit_items))
    for _ in range(epochs):
        grad_w = 0.0
        grad_b = 0.0
        for s in fit_items:
            pred = _sigmoid(w * s.raw_verifier_score + b)
            err = pred - (1.0 if s.correct else 0.0)
            grad_w += err * s.raw_verifier_score
            grad_b += err
        w -= lr * (grad_w / n)
        b -= lr * (grad_b / n)

    probs = [_sigmoid(w * s.raw_verifier_score + b) for s in fit_items]
    labels = [s.correct for s in fit_items]
    brier, ece = compute_brier_and_ece(probs, labels)

    return CalibrationMetrics(
        fit_split=fit_split,
        n_samples=len(fit_items),
        slope=round(w, 6),
        intercept=round(b, 6),
        brier_score=brier,
        ece=ece,
    )


__all__ = [
    "CalibrationMetrics",
    "CalibrationSample",
    "compute_brier_and_ece",
    "fit_logistic_calibration",
]
