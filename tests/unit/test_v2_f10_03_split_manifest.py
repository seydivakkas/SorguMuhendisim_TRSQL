"""Tests for V2/F10.03 — DB-level disjoint split manifest and holdout isolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from benchmarks.splits import (
    SplitEntry,
    SplitLeakageError,
    SplitManifest,
    SplitRole,
    TuningPurpose,
    assert_tuning_allowed,
    load_split_manifest,
)

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f10_03_train_dev_calibration_holdout_are_db_disjoint() -> None:
    """V2-T-F10.03-01: Train/dev/calibration/holdout DBs and schemas are strictly disjoint."""
    manifest = load_split_manifest(ROOT / "datasets" / "manifests" / "enterprise_v2.toml")
    db_ids = {s.db_id for s in manifest.splits}
    schema_hashes = {s.schema_hash for s in manifest.splits}
    assert len(db_ids) == 4
    assert len(schema_hashes) == 4

    # Overlapping DB ID between train and holdout is rejected
    with pytest.raises(ValueError, match="DB çakışması"):
        SplitManifest(
            manifest_id="bad-overlap",
            splits=(
                SplitEntry(
                    split=SplitRole.TRAIN,
                    db_id="shared_db",
                    schema_family="f1",
                    schema_hash="a" * 64,
                    dataset_sha256="b" * 64,
                    question_id_prefix="TRN-",
                    allow_training=True,
                ),
                SplitEntry(
                    split=SplitRole.HOLDOUT,
                    db_id="shared_db",
                    schema_family="f2",
                    schema_hash="c" * 64,
                    dataset_sha256="d" * 64,
                    question_id_prefix="HLD-",
                ),
            ),
        )


def test_v2_f10_03_eval_and_holdout_blocked_from_rag_and_threshold_tuning() -> None:
    """V2-T-F10.03-02: Holdout/eval questions cannot enter RAG or threshold tuning."""
    manifest = load_split_manifest(ROOT / "datasets" / "manifests" / "enterprise_v2.toml")

    assert_tuning_allowed(manifest, SplitRole.HOLDOUT, TuningPurpose.FINAL_EVALUATION)
    assert_tuning_allowed(manifest, SplitRole.CALIBRATION, TuningPurpose.THRESHOLD_CALIBRATION)
    assert_tuning_allowed(manifest, SplitRole.TRAIN, TuningPurpose.RAG_EXAMPLES)

    with pytest.raises(SplitLeakageError, match="RAG"):
        assert_tuning_allowed(manifest, SplitRole.HOLDOUT, TuningPurpose.RAG_EXAMPLES)
    with pytest.raises(SplitLeakageError, match="eşik kalibrasyonuna"):
        assert_tuning_allowed(manifest, SplitRole.HOLDOUT, TuningPurpose.THRESHOLD_CALIBRATION)
    with pytest.raises(SplitLeakageError, match="RAG"):
        assert_tuning_allowed(manifest, SplitRole.DEV, TuningPurpose.RAG_EXAMPLES)
