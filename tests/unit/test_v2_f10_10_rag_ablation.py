"""Tests for V2/F10.10 strict single-factor leave-one-out RAG ablation."""

from __future__ import annotations

import pytest

from experiments.v2.rag import AblationConfig, verify_single_factor_ablation


def test_v2_t_f10_10_01_single_factor_toggle_verified() -> None:
    """V2-T-F10.10-01: Toggling only dense retrieval under same seed/warmup identifies exact factor."""
    ds_hash = "a" * 64
    base = AblationConfig(run_id="rag-base", seed=42, dataset_hash=ds_hash, warmup_state="cold")
    no_dense = base.model_copy(update={"run_id": "rag-no-dense", "dense": False})

    toggled = verify_single_factor_ablation(base, no_dense)
    assert toggled == "dense"


def test_v2_t_f10_10_02_multi_factor_or_regime_drift_rejected() -> None:
    """V2-T-F10.10-02: Changing multiple RAG factors or mixing cold/warm warmup fails closed."""
    ds_hash = "a" * 64
    base = AblationConfig(run_id="rag-base", seed=42, dataset_hash=ds_hash, warmup_state="cold")

    multi_change = base.model_copy(update={"run_id": "rag-multi", "bm25": False, "rules": False})
    with pytest.raises(ValueError, match="birden fazla"):
        verify_single_factor_ablation(base, multi_change)

    warm_drift = base.model_copy(update={"run_id": "rag-warm", "few_shot": False, "warmup_state": "warm"})
    with pytest.raises(ValueError, match="soğuk"):
        verify_single_factor_ablation(base, warm_drift)
