"""Tests for V2/F0.01 — v1.0 baseline manifest pinning and verification."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.baseline_manifest import (
    V1_REFERENCE_COMMIT,
    BaselineError,
    build_baseline_manifest,
    load_baseline_manifest,
    verify_baseline_manifest,
)

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f0_01_manifest_deterministic_and_verified() -> None:
    """V2-T-F0.01-01: Manifest produces identical hashes on the pinned commit."""
    pinned = load_baseline_manifest(ROOT / "docs" / "releases" / "v1-baseline-manifest.json")
    verify_baseline_manifest(pinned, ROOT, from_git=True)

    rebuilt_a = build_baseline_manifest(ROOT, from_git=True)
    rebuilt_b = build_baseline_manifest(ROOT, from_git=True)
    assert rebuilt_a == rebuilt_b
    assert rebuilt_a.manifest_sha256 == pinned.manifest_sha256
    assert pinned.reference_commit == V1_REFERENCE_COMMIT
    assert len(pinned.adr_ids) == 17
    assert pinned.test_inventory.total_collected == 420
    assert pinned.test_inventory.passed == 415
    assert pinned.test_inventory.skipped == 5
    assert pinned.test_inventory.security_count == 166


def test_v2_f0_01_rejects_missing_file_and_sha_mismatch(tmp_path: Path) -> None:
    """V2-T-F0.01-02: Missing reference resource or mismatched SHA/commit is rejected."""
    pinned = load_baseline_manifest(ROOT / "docs" / "releases" / "v1-baseline-manifest.json")

    with pytest.raises(BaselineError, match="Referans commit"):
        verify_baseline_manifest(pinned, ROOT, expected_commit="0" * 40)

    tampered = pinned.model_copy(update={"manifest_sha256": "f" * 64})
    with pytest.raises(BaselineError, match="bütünlük özeti"):
        verify_baseline_manifest(tampered, ROOT)

    # Synthetic mini repo with missing file and mutated file content
    sample_file = tmp_path / "AGENTS.md"
    sample_file.write_text("original", encoding="utf-8")
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0001-test.md").write_text("# ADR", encoding="utf-8")
    (tmp_path / "docs" / "releases").mkdir(parents=True)
    (tmp_path / "docs" / "releases" / "v1-security-test-ids.txt").write_text("t1\n", encoding="utf-8")

    mini = build_baseline_manifest(
        tmp_path,
        files=("AGENTS.md",),
        adr_ids=("0001",),
        total_collected=1,
        passed=1,
        skipped=0,
        security_count=1,
    )
    verify_baseline_manifest(mini, tmp_path)

    sample_file.write_text("mutated", encoding="utf-8")
    with pytest.raises(BaselineError, match="SHA-256 uyuşmazlığı"):
        verify_baseline_manifest(mini, tmp_path)

    sample_file.unlink()
    with pytest.raises(BaselineError, match="Eksik referans dosyası"):
        verify_baseline_manifest(mini, tmp_path)
