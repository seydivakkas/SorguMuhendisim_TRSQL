"""Tests for V2/F5.01 — Manifest-backed Model Profile Registry."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from backend.core import (
    AssetEntry,
    AssetKind,
    AssetManifest,
    AssetUsage,
    ConfigError,
    ProfileKind,
    RuntimeProfile,
)
from backend.model_engine import ModelProfileRegistry

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f5_01_loads_selected_production_profiles_with_manifest_backing() -> None:
    """V2-T-F5.01-01: Selected Hati and XiYan profiles load and activate against models/manifest.toml."""
    reg = ModelProfileRegistry.from_paths(
        ROOT / "configs" / "profiles",
        ROOT / "models" / "manifest.toml",
    )
    assert {"hati-enterprise", "xiyansql-fast"}.issubset(set(reg.profile_ids()))

    hati_profile, hati_asset = reg.activate("hati-enterprise")
    assert hati_profile.context_length == 5120
    assert hati_asset.sha256 == "6f6b7c7325de943c4eec24d6dcfdf445af645b28a6de96104a397ef0f3471415"

    xiyan_profile, xiyan_asset = reg.activate("xiyansql-fast")
    assert xiyan_profile.context_length == 8192
    assert xiyan_asset.sha256 == "78fa28d0c53fb56498ea92d7ec13d9b3485e7264afe61aa783ef58e01422e278"


def test_v2_f5_01_blocks_activation_when_license_or_hash_missing_or_mismatched(
    tmp_path: Path,
) -> None:
    """V2-T-F5.01-02: Missing manifest entry, NC license in production, or SHA mismatch blocks activation."""
    profile = RuntimeProfile(
        profile_id="hati-enterprise",
        kind=ProfileKind.PRODUCTION,
        model_key="hati-glint-sql-9b",
        quantization="Q4_K_M",
        context_length=5120,
        thinking_threshold=0.8,
        vote_candidates=1,
        vote_threshold=0.8,
        max_attempts=3,
        grammar_constrained=False,
    )

    # 1. Missing model entry in manifest
    other_asset = AssetEntry(
        asset_id="other-model",
        kind=AssetKind.MODEL,
        source_repo="org/other",
        source_revision="rev1",
        license="apache-2.0",
        allowed_usages=(AssetUsage.INFERENCE,),
        commercial_allowed=True,
        sha256="a" * 64,
        size_bytes=10,
        local_path="models/weights/other.Q4_K_M.gguf",
    )
    missing_reg = ModelProfileRegistry({"hati-enterprise": profile}, AssetManifest(assets=(other_asset,)))
    with pytest.raises(ConfigError, match="bulunamadı"):
        missing_reg.activate("hati-enterprise")

    # 2. Non-commercial model blocked in production profile
    nc_asset = AssetEntry(
        asset_id="hati-glint-sql-9b",
        kind=AssetKind.MODEL,
        source_repo="org/hati",
        source_revision="rev1",
        license="cc-by-nc-4.0",
        allowed_usages=(AssetUsage.INFERENCE,),
        commercial_allowed=False,
        sha256="a" * 64,
        size_bytes=10,
        local_path="models/weights/hati.Q4_K_M.gguf",
    )
    nc_reg = ModelProfileRegistry({"hati-enterprise": profile}, AssetManifest(assets=(nc_asset,)))
    with pytest.raises(ConfigError, match="ticari izni olmayan"):
        nc_reg.activate("hati-enterprise")

    # 3. File SHA-256 mismatch blocked when verify_file=True
    weight_file = tmp_path / "models" / "weights" / "hati.Q4_K_M.gguf"
    weight_file.parent.mkdir(parents=True)
    weight_file.write_bytes(b"real-payload")
    bad_hash_asset = AssetEntry(
        asset_id="hati-glint-sql-9b",
        kind=AssetKind.MODEL,
        source_repo="org/hati",
        source_revision="rev1",
        license="apache-2.0",
        allowed_usages=(AssetUsage.INFERENCE,),
        commercial_allowed=True,
        sha256="0" * 64,
        size_bytes=len(b"real-payload"),
        local_path="models/weights/hati.Q4_K_M.gguf",
    )
    hash_reg = ModelProfileRegistry({"hati-enterprise": profile}, AssetManifest(assets=(bad_hash_asset,)))
    with pytest.raises(ConfigError, match="SHA-256 uyuşmazlığı"):
        hash_reg.activate("hati-enterprise", weights_root=tmp_path, verify_file=True)

    # Matching hash succeeds
    good_asset = bad_hash_asset.model_copy(update={"sha256": hashlib.sha256(b"real-payload").hexdigest()})
    good_reg = ModelProfileRegistry({"hati-enterprise": profile}, AssetManifest(assets=(good_asset,)))
    _, activated = good_reg.activate("hati-enterprise", weights_root=tmp_path, verify_file=True)
    assert activated.asset_id == "hati-glint-sql-9b"
