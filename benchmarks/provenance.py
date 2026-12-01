"""Clean-commit experiment provenance and deterministic run IDs (V2/F0.02)."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.hardware import get_git_commit, is_git_dirty

_SENSITIVE_KEY_TOKENS: tuple[str, ...] = (
    "secret",
    "token",
    "password",
    "passwd",
    "dsn",
    "api_key",
    "private_key",
    "auth",
    "credential",
    "userprofile",
    "home",
    "appdata",
    "localappdata",
)


class DirtyProvenanceError(RuntimeError):
    """Raised when an acceptance report is requested from a dirty Git working tree."""


class RunManifest(BaseModel):
    """Immutable provenance record for a single benchmark or evaluation run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    experiment_name: str = Field(min_length=1)
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    tree_hash: str = Field(pattern=r"^[0-9a-f]{40}$")
    git_dirty: bool
    dataset_sha: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_sha: str = Field(pattern=r"^[0-9a-f]{64}$")
    effective_config: dict[str, Any]
    seed: int = Field(ge=0)
    environment: dict[str, Any]
    artifact_checksums: dict[str, str] = Field(default_factory=dict)
    created_at: datetime


def get_git_tree_hash(repo_root: str | Path | None = None) -> str | None:
    """Return the Git tree hash of ``HEAD``, or ``None`` if unavailable."""
    exe = shutil.which("git")
    if exe is None:
        return None
    cwd = Path(repo_root) if repo_root is not None else None
    try:
        proc = subprocess.run(  # noqa: S603
            [exe, "rev-parse", "HEAD^{tree}"],
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    tree_hash = proc.stdout.strip()
    return tree_hash or None


def sanitize_environment(env: Mapping[str, Any]) -> dict[str, Any]:
    """Strip sensitive keys and local filesystem path secrets from environment metadata."""
    cleaned: dict[str, Any] = {}
    for key in sorted(env):
        lowered = key.lower()
        if any(tok in lowered for tok in _SENSITIVE_KEY_TOKENS):
            continue
        value = env[key]
        if isinstance(value, str) and ("://" in value or value.startswith(("/", "\\")) or ":\\" in value):
            # Omit raw local filesystem paths or URLs containing host/credential details.
            continue
        cleaned[key] = value
    return cleaned


def default_environment_snapshot() -> dict[str, Any]:
    """Collect a minimal, non-secret runtime environment descriptor."""
    return {
        "os": platform.system(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
    }


def compute_run_id(
    *,
    commit: str,
    tree_hash: str,
    dataset_sha: str,
    model_sha: str,
    effective_config: Mapping[str, Any],
    seed: int,
    environment: Mapping[str, Any],
) -> str:
    """Compute ``SHA256(canonical_json(commit, tree_hash, dataset_sha, model_sha, config, seed, env))``."""
    payload = {
        "commit": commit,
        "tree_hash": tree_hash,
        "dataset_sha": dataset_sha,
        "model_sha": model_sha,
        "effective_config": dict(effective_config),
        "seed": seed,
        "environment": dict(environment),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_run_manifest(
    *,
    experiment_name: str,
    dataset_sha: str,
    model_sha: str,
    effective_config: Mapping[str, Any],
    seed: int = 42,
    repo_root: Path | None = None,
    commit: str | None = None,
    tree_hash: str | None = None,
    git_dirty: bool | None = None,
    environment: Mapping[str, Any] | None = None,
    artifact_checksums: Mapping[str, str] | None = None,
    now: Callable[[], datetime] | None = None,
) -> RunManifest:
    """Build a ``RunManifest`` with deterministic ``run_id`` and sanitized environment."""
    resolved_commit = commit if commit is not None else get_git_commit(repo_root)
    if resolved_commit is None:
        raise DirtyProvenanceError("Git commit kimliği alınamadı; deney izlenebilirliği sağlanamıyor.")

    resolved_tree = tree_hash if tree_hash is not None else get_git_tree_hash(repo_root)
    if resolved_tree is None:
        raise DirtyProvenanceError("Git ağaç özeti (tree hash) alınamadı.")

    resolved_dirty = git_dirty if git_dirty is not None else is_git_dirty(repo_root)
    raw_env = default_environment_snapshot() if environment is None else dict(environment)
    clean_env = sanitize_environment(raw_env)
    config_copy = dict(effective_config)

    run_id = compute_run_id(
        commit=resolved_commit,
        tree_hash=resolved_tree,
        dataset_sha=dataset_sha,
        model_sha=model_sha,
        effective_config=config_copy,
        seed=seed,
        environment=clean_env,
    )
    timestamp = now() if now is not None else datetime.now(UTC)
    return RunManifest(
        run_id=run_id,
        experiment_name=experiment_name,
        commit=resolved_commit,
        tree_hash=resolved_tree,
        git_dirty=resolved_dirty,
        dataset_sha=dataset_sha,
        model_sha=model_sha,
        effective_config=config_copy,
        seed=seed,
        environment=clean_env,
        artifact_checksums=dict(artifact_checksums or {}),
        created_at=timestamp,
    )


def validate_for_acceptance_report(manifest: RunManifest) -> None:
    """Reject dirty working tree runs from serving as acceptance or release evidence."""
    if manifest.git_dirty:
        raise DirtyProvenanceError(
            "Kirli çalışma ağacı (git_dirty=true) ile üretilen koşu kabul raporu olarak kullanılamaz."
        )
    expected_id = compute_run_id(
        commit=manifest.commit,
        tree_hash=manifest.tree_hash,
        dataset_sha=manifest.dataset_sha,
        model_sha=manifest.model_sha,
        effective_config=manifest.effective_config,
        seed=manifest.seed,
        environment=manifest.environment,
    )
    if manifest.run_id != expected_id:
        raise DirtyProvenanceError("RunManifest run_id bütünlük özeti doğrulanamadı.")


__all__ = [
    "DirtyProvenanceError",
    "RunManifest",
    "compute_run_id",
    "create_run_manifest",
    "default_environment_snapshot",
    "get_git_tree_hash",
    "sanitize_environment",
    "validate_for_acceptance_report",
]
