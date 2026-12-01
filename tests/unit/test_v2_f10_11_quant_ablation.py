"""Tests for V2/F10.11 controlled GGUF quantization ablation comparisons."""

from __future__ import annotations

import pytest

from experiments.v2.quantization import QuantizationRun, compare_quantization_runs


def test_v2_t_f10_11_01_compatible_q4_vs_q5_comparison_succeeds() -> None:
    """V2-T-F10.11-01: Identical base model, tokenizer, and n_ctx compares Q4_K_M vs Q5_K_M."""
    ds_hash = "d" * 64
    q4 = QuantizationRun(
        run_id="q4",
        base_model_id="Hati-9B",
        tokenizer_id="hati-tok-v1",
        n_ctx=8192,
        quant_format="Q4_K_M",
        artifact_ext=".gguf",
        model_sha256="1" * 64,
        dataset_hash=ds_hash,
        peak_process_vram_mib=5400.0,
        peak_device_vram_mib=6200.0,
        oom_occurred=False,
        ex_rate=0.72,
    )
    q5 = QuantizationRun(
        run_id="q5",
        base_model_id="Hati-9B",
        tokenizer_id="hati-tok-v1",
        n_ctx=8192,
        quant_format="Q5_K_M",
        artifact_ext=".gguf",
        model_sha256="2" * 64,
        dataset_hash=ds_hash,
        peak_process_vram_mib=6100.0,
        peak_device_vram_mib=6900.0,
        oom_occurred=False,
        ex_rate=0.75,
    )
    comp = compare_quantization_runs(q4, q5)
    assert comp.ex_delta == pytest.approx(0.03)
    assert comp.process_vram_delta_mib == pytest.approx(700.0)


def test_v2_t_f10_11_02_oom_or_different_base_model_rejected() -> None:
    """V2-T-F10.11-02: OOM runs and cross-model pairings are blocked from ablation comparison."""
    ds_hash = "d" * 64
    q4 = QuantizationRun(
        run_id="q4",
        base_model_id="Hati-9B",
        tokenizer_id="hati-tok-v1",
        n_ctx=8192,
        quant_format="Q4_K_M",
        artifact_ext=".gguf",
        model_sha256="1" * 64,
        dataset_hash=ds_hash,
        peak_process_vram_mib=5400.0,
        peak_device_vram_mib=6200.0,
        oom_occurred=False,
        ex_rate=0.72,
    )
    q8_oom = q4.model_copy(update={"run_id": "q8", "quant_format": "Q8_0", "oom_occurred": True})
    with pytest.raises(ValueError, match="OOM"):
        compare_quantization_runs(q4, q8_oom)

    diff_model = q4.model_copy(update={"run_id": "xiyan", "base_model_id": "XiYanSQL-7B"})
    with pytest.raises(ValueError, match="base_model_id"):
        compare_quantization_runs(q4, diff_model)
