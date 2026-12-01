"""Strict single-factor leave-one-out RAG ablation verifier (V2/F10.10)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.core import Contract

_RAG_FACTORS = ("bm25", "dense", "rules", "values", "few_shot")


class AblationConfig(Contract):
    """Fixed-seed, fixed-dataset, warm/cold-labeled RAG toggle configuration."""

    run_id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    num_threads: int = Field(default=4, ge=1)
    dataset_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    warmup_state: Literal["cold", "warm"] = "cold"
    bm25: bool = True
    dense: bool = True
    rules: bool = True
    values: bool = True
    few_shot: bool = True


def verify_single_factor_ablation(baseline: AblationConfig, candidate: AblationConfig) -> str:
    """Confirm that ``candidate`` alters exactly ONE RAG factor under identical seed & cache regime."""
    if baseline.seed != candidate.seed:
        raise ValueError("Leave-one-out ablasyonda rastgelelik tohumu (seed) sabit kalmalıdır.")
    if baseline.num_threads != candidate.num_threads:
        raise ValueError("Leave-one-out ablasyonda num_threads sabit kalmalıdır.")
    if baseline.dataset_hash != candidate.dataset_hash:
        raise ValueError("Leave-one-out ablasyonda veri kümesi hash'i aynı olmalıdır.")
    if baseline.warmup_state != candidate.warmup_state:
        raise ValueError("Sıcak (warm) ve soğuk (cold) koşular aynı ablazyon çiftinde karıştırılamaz.")

    changed = [f for f in _RAG_FACTORS if getattr(baseline, f) != getattr(candidate, f)]
    if not changed:
        raise ValueError("Ablasyon adayı temel konfigürasyondan hiç farklı değil.")
    if len(changed) > 1:
        raise ValueError(
            f"Leave-one-out kuralı ihlali: birden fazla değişken aynı anda değişti ({', '.join(changed)})."
        )
    return changed[0]


__all__ = [
    "AblationConfig",
    "verify_single_factor_ablation",
]
