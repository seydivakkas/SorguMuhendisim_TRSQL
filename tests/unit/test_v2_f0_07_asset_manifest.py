"""Tests for V2/F0.07 — Model and dataset asset manifests."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from backend.core import (
    AssetEntry,
    AssetKind,
    AssetUsage,
    ConfigError,
    load_asset_manifest,
    validate_asset_usage,
    verify_asset_file,
)

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f0_07_manifests_load_and_synthetic_asset_verifies(tmp_path: Path) -> None:
    """V2-T-F0.07-01: Repository manifests load and synthetic asset verifies by hash and bytes."""
    model_manifest = load_asset_manifest(ROOT / "models" / "manifest.toml")
    assert model_manifest.get("hati-glint-sql-9b").kind is AssetKind.MODEL
    assert model_manifest.get("bge-m3-gguf").kind is AssetKind.EMBEDDING

    dataset_manifest = load_asset_manifest(ROOT / "datasets" / "manifest.toml")
    birdturk = dataset_manifest.get("birdturk-dev")
    assert birdturk.commercial_allowed is False
    assert birdturk.allowed_usages == (AssetUsage.EVALUATION_ONLY,)
    validate_asset_usage(birdturk, AssetUsage.EVALUATION_ONLY)

    # Synthetic asset verification
    payload = b"synthetic-gguf-header-payload"
    digest = hashlib.sha256(payload).hexdigest()
    asset_file = tmp_path / "models" / "weights" / "synth.gguf"
    asset_file.parent.mkdir(parents=True)
    asset_file.write_bytes(payload)

    entry = AssetEntry(
        asset_id="synth-model",
        kind=AssetKind.MODEL,
        source_repo="org/synth",
        source_revision="1234567890abcdef",
        license="apache-2.0",
        allowed_usages=(AssetUsage.INFERENCE,),
        commercial_allowed=True,
        sha256=digest,
        size_bytes=len(payload),
        local_path="models/weights/synth.gguf",
    )
    resolved = verify_asset_file(entry, tmp_path)
    assert resolved == asset_file.resolve()


def test_v2_f0_07_rejects_hash_mismatch_and_nc_training(tmp_path: Path) -> None:
    """V2-T-F0.07-02: SHA-256 mismatch, size mismatch, absolute paths, and NC training fail."""
    dataset_manifest = load_asset_manifest(ROOT / "datasets" / "manifest.toml")
    birdturk = dataset_manifest.get("birdturk-dev")

    # NC dataset cannot be used for training (ADR-0009)
    with pytest.raises(ConfigError, match="ADR-0009"):
        validate_asset_usage(birdturk, AssetUsage.TRAINING)

    # Manifest entry declaring NC + training or commercial_allowed=True is rejected at parse time
    with pytest.raises(ValueError, match="ADR-0009"):
        AssetEntry(
            asset_id="bad-nc-train",
            kind=AssetKind.DATASET,
            source_repo="org/nc",
            source_revision="abc",
            license="cc-by-nc-sa-4.0",
            allowed_usages=(AssetUsage.TRAINING,),
            commercial_allowed=False,
            sha256="a" * 64,
            size_bytes=10,
            local_path="datasets/nc.json",
        )

    # Absolute path rejected
    with pytest.raises(ValueError, match="göreli yol"):
        AssetEntry(
            asset_id="bad-abs",
            kind=AssetKind.MODEL,
            source_repo="org/m",
            source_revision="abc",
            license="apache-2.0",
            allowed_usages=(AssetUsage.INFERENCE,),
            commercial_allowed=True,
            sha256="a" * 64,
            size_bytes=10,
            local_path="C:\\secret\\model.gguf",
        )

    # Hash and byte size mismatch rejected on verification
    payload = b"actual-bytes"
    entry = AssetEntry(
        asset_id="synth",
        kind=AssetKind.MODEL,
        source_repo="org/m",
        source_revision="abc",
        license="apache-2.0",
        allowed_usages=(AssetUsage.INFERENCE,),
        commercial_allowed=True,
        sha256="f" * 64,
        size_bytes=len(payload),
        local_path="models/weights/m.gguf",
    )
    weight = tmp_path / "models" / "weights" / "m.gguf"
    weight.parent.mkdir(parents=True)
    weight.write_bytes(payload)

    with pytest.raises(ConfigError, match="SHA-256 uyuşmazlığı"):
        verify_asset_file(entry, tmp_path)

    bad_size = entry.model_copy(update={"sha256": hashlib.sha256(payload).hexdigest(), "size_bytes": 999})
    with pytest.raises(ConfigError, match="Boyut uyuşmazlığı"):
        verify_asset_file(bad_size, tmp_path)
