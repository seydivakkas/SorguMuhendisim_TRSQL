"""Tests for V2/F0.02 — Clean-commit experiment provenance protocol."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from benchmarks.provenance import (
    DirtyProvenanceError,
    create_run_manifest,
    validate_for_acceptance_report,
)

_COMMIT = "a" * 40
_TREE = "b" * 40
_DATASET_SHA = "c" * 64
_MODEL_SHA = "d" * 64


def test_v2_f0_02_clean_synthetic_run_is_reproducible() -> None:
    """V2-T-F0.02-01: Identical clean synthetic inputs yield identical run_id and pass validation."""
    fixed_time = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    env = {
        "os": "Linux",
        "python_version": "3.11.9",
        "TRSQL_PG_DSN": "postgresql://secret@host/db",
        "USERPROFILE": "C:\\Users\\secret",
    }
    config = {"profile": "hati-enterprise", "context_length": 5120, "seed": 42}

    m1 = create_run_manifest(
        experiment_name="v2-b0-synthetic",
        dataset_sha=_DATASET_SHA,
        model_sha=_MODEL_SHA,
        effective_config=config,
        seed=42,
        commit=_COMMIT,
        tree_hash=_TREE,
        git_dirty=False,
        environment=env,
        now=lambda: fixed_time,
    )
    m2 = create_run_manifest(
        experiment_name="v2-b0-synthetic",
        dataset_sha=_DATASET_SHA,
        model_sha=_MODEL_SHA,
        effective_config=dict(reversed(list(config.items()))),
        seed=42,
        commit=_COMMIT,
        tree_hash=_TREE,
        git_dirty=False,
        environment=env,
        now=lambda: fixed_time,
    )

    assert m1.run_id == m2.run_id
    assert "TRSQL_PG_DSN" not in m1.environment
    assert "USERPROFILE" not in m1.environment
    assert m1.environment == {"os": "Linux", "python_version": "3.11.9"}
    validate_for_acceptance_report(m1)

    m_different_seed = create_run_manifest(
        experiment_name="v2-b0-synthetic",
        dataset_sha=_DATASET_SHA,
        model_sha=_MODEL_SHA,
        effective_config=config,
        seed=43,
        commit=_COMMIT,
        tree_hash=_TREE,
        git_dirty=False,
        environment=env,
        now=lambda: fixed_time,
    )
    assert m_different_seed.run_id != m1.run_id


def test_v2_f0_02_dirty_run_blocks_acceptance_report() -> None:
    """V2-T-F0.02-02: git_dirty=True is rejected by acceptance report validation."""
    dirty_manifest = create_run_manifest(
        experiment_name="v2-b0-dirty",
        dataset_sha=_DATASET_SHA,
        model_sha=_MODEL_SHA,
        effective_config={"profile": "xiyansql-fast"},
        seed=42,
        commit=_COMMIT,
        tree_hash=_TREE,
        git_dirty=True,
        environment={"os": "Windows"},
        now=lambda: datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
    )

    with pytest.raises(DirtyProvenanceError, match="Kirli çalışma ağacı"):
        validate_for_acceptance_report(dirty_manifest)

    tampered = dirty_manifest.model_copy(update={"git_dirty": False})
    validate_for_acceptance_report(tampered)

    corrupted_id = tampered.model_copy(update={"run_id": "0" * 64})
    with pytest.raises(DirtyProvenanceError, match="run_id"):
        validate_for_acceptance_report(corrupted_id)
