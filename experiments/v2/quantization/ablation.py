"""Controlled GGUF quantization ablation comparator forbidding OOM/model drift (V2/F10.11)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.core import Contract

QuantFormat = Literal["Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0"]


class QuantizationRun(Contract):
    """Single quantization benchmark run tracking GGUF SHA-256 and process/device VRAM separately."""

    run_id: str = Field(min_length=1)
    base_model_id: str = Field(min_length=1)
    tokenizer_id: str = Field(min_length=1)
    n_ctx: int = Field(gt=0)
    quant_format: QuantFormat
    artifact_ext: str = ".gguf"
    model_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dataset_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    peak_process_vram_mib: float = Field(gt=0.0)
    peak_device_vram_mib: float = Field(gt=0.0)
    oom_occurred: bool = False
    ex_rate: float = Field(ge=0.0, le=1.0)


class QuantComparison(Contract):
    """Verified Q4/Q5/Q8 quantization delta on an identical model, tokenizer, and context window."""

    left_run_id: str
    right_run_id: str
    base_model_id: str
    ex_delta: float
    process_vram_delta_mib: float
    device_vram_delta_mib: float


def compare_quantization_runs(left: QuantizationRun, right: QuantizationRun) -> QuantComparison:
    """Compare two quantization runs only when model, tokenizer, n_ctx, GGUF, & no-OOM match."""
    for run in (left, right):
        if run.artifact_ext.strip().lower() != ".gguf":
            raise ValueError(f"Yalnız izinli '.gguf' niceleme biçimi desteklenir: {run.artifact_ext}")
        if run.oom_occurred:
            raise ValueError(f"OOM oluşan koşu ('{run.run_id}') başarılı karşılaştırmaya alınamaz.")

    if left.base_model_id != right.base_model_id:
        raise ValueError("Niceleme ablasyonunda temel model (base_model_id) aynı olmalıdır.")
    if left.tokenizer_id != right.tokenizer_id:
        raise ValueError("Niceleme ablasyonunda tokenizer aynı olmalıdır.")
    if left.n_ctx != right.n_ctx:
        raise ValueError("Niceleme ablasyonunda bağlam uzunluğu (n_ctx) aynı olmalıdır.")
    if left.dataset_hash != right.dataset_hash:
        raise ValueError("Niceleme ablasyonunda veri kümesi hash'i aynı olmalıdır.")

    return QuantComparison(
        left_run_id=left.run_id,
        right_run_id=right.run_id,
        base_model_id=left.base_model_id,
        ex_delta=round(right.ex_rate - left.ex_rate, 6),
        process_vram_delta_mib=round(right.peak_process_vram_mib - left.peak_process_vram_mib, 2),
        device_vram_delta_mib=round(right.peak_device_vram_mib - left.peak_device_vram_mib, 2),
    )


__all__ = [
    "QuantComparison",
    "QuantFormat",
    "QuantizationRun",
    "compare_quantization_runs",
]
