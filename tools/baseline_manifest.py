"""Machine-verifiable v1.0 baseline manifest builder and verifier (V2/F0.01)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

V1_REFERENCE_COMMIT = "bee9cf22fc88983eef8aa53970e873ee8e462136"

V1_BASELINE_FILES: tuple[str, ...] = (
    "AGENTS.md",
    "pyproject.toml",
    "backend/boundaries.toml",
    "backend/core/contracts.py",
    "backend/core/ports.py",
    "backend/core/config.py",
    "configs/default.toml",
    "docs/adr/README.md",
    "docs/roadmap.md",
    "docs/evaluation/evaluation-plan.md",
    "experiments/reports/ablation-summary.md",
)

V1_ADR_IDS: tuple[str, ...] = tuple(f"{idx:04d}" for idx in range(1, 18))


class BaselineError(ValueError):
    """Raised when a baseline manifest is incomplete or fails verification."""


class BaselineFileEntry(BaseModel):
    """Pinned SHA-256 digest and byte size of a reference repository file."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)


class BaselineTestInventory(BaseModel):
    """Historical v1.0 test suite counts recorded at the reference commit."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_collected: int = Field(ge=0)
    passed: int = Field(ge=0)
    skipped: int = Field(ge=0)
    security_count: int = Field(ge=0)
    security_ids_file: str = Field(min_length=1)


class BaselineManifest(BaseModel):
    """Immutable manifest pinning the v1.0 reference commit, ADRs, tests, and file hashes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = "1.0.0"
    reference_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    adr_ids: tuple[str, ...]
    test_inventory: BaselineTestInventory
    files: tuple[BaselineFileEntry, ...]
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def compute_file_sha256(path: Path) -> str:
    """Compute lowercase hexadecimal SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_git_blob(repo_root: Path, commit: str, rel_path: str) -> bytes:
    exe = shutil.which("git")
    if exe is None:
        raise BaselineError("git çalıştırılabilir dosyası bulunamadı.")
    proc = subprocess.run(  # noqa: S603
        [exe, "show", f"{commit}:{rel_path}"],
        cwd=str(repo_root),
        capture_output=True,
        timeout=10.0,
        check=False,
    )
    if proc.returncode != 0:
        raise BaselineError(f"Git referans dosyası okunamadı ({commit}:{rel_path}).")
    return proc.stdout


def _manifest_digest(
    *,
    version: str,
    reference_commit: str,
    adr_ids: tuple[str, ...],
    test_inventory: BaselineTestInventory,
    files: tuple[BaselineFileEntry, ...],
) -> str:
    payload = {
        "version": version,
        "reference_commit": reference_commit,
        "adr_ids": list(adr_ids),
        "test_inventory": test_inventory.model_dump(mode="json"),
        "files": [entry.model_dump(mode="json") for entry in files],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_baseline_manifest(
    repo_root: Path,
    *,
    reference_commit: str = V1_REFERENCE_COMMIT,
    files: Sequence[str] = V1_BASELINE_FILES,
    adr_ids: Sequence[str] = V1_ADR_IDS,
    total_collected: int = 420,
    passed: int = 415,
    skipped: int = 5,
    security_count: int = 166,
    security_ids_file: str = "docs/releases/v1-security-test-ids.txt",
    from_git: bool = False,
) -> BaselineManifest:
    """Build a deterministic ``BaselineManifest`` from files under ``repo_root`` or ``reference_commit``."""
    sorted_paths = tuple(sorted(files))
    entries: list[BaselineFileEntry] = []
    for rel_path in sorted_paths:
        if from_git:
            raw = _read_git_blob(repo_root, reference_commit, rel_path)
        else:
            target = repo_root / rel_path
            if not target.is_file():
                raise BaselineError(f"Referans dosyası bulunamadı: {rel_path}")
            raw = target.read_bytes()
        entries.append(
            BaselineFileEntry(
                path=rel_path,
                sha256=hashlib.sha256(raw).hexdigest(),
                size_bytes=len(raw),
            )
        )

    sec_file = repo_root / security_ids_file
    if not sec_file.is_file():
        raise BaselineError(f"Güvenlik test envanteri bulunamadı: {security_ids_file}")

    adr_tuple = tuple(adr_ids)
    file_tuple = tuple(entries)
    inventory = BaselineTestInventory(
        total_collected=total_collected,
        passed=passed,
        skipped=skipped,
        security_count=security_count,
        security_ids_file=security_ids_file,
    )
    digest = _manifest_digest(
        version="1.0.0",
        reference_commit=reference_commit,
        adr_ids=adr_tuple,
        test_inventory=inventory,
        files=file_tuple,
    )
    return BaselineManifest(
        version="1.0.0",
        reference_commit=reference_commit,
        adr_ids=adr_tuple,
        test_inventory=inventory,
        files=file_tuple,
        manifest_sha256=digest,
    )


def verify_baseline_manifest(
    manifest: BaselineManifest,
    repo_root: Path,
    *,
    expected_commit: str = V1_REFERENCE_COMMIT,
    from_git: bool = False,
) -> None:
    """Verify commit pin, self-digest, ADRs, security test list, and all file SHA-256 digests."""
    if manifest.reference_commit != expected_commit:
        raise BaselineError(
            f"Referans commit uyuşmuyor: beklenen {expected_commit}, gelen {manifest.reference_commit}"
        )

    expected_digest = _manifest_digest(
        version=manifest.version,
        reference_commit=manifest.reference_commit,
        adr_ids=manifest.adr_ids,
        test_inventory=manifest.test_inventory,
        files=manifest.files,
    )
    if manifest.manifest_sha256 != expected_digest:
        raise BaselineError("Manifest bütünlük özeti (manifest_sha256) doğrulanamadı.")

    for adr_id in manifest.adr_ids:
        matches = list((repo_root / "docs" / "adr").glob(f"{adr_id}-*.md"))
        if not matches:
            raise BaselineError(f"Eksik ADR kaydı: ADR-{adr_id}")

    sec_path = repo_root / manifest.test_inventory.security_ids_file
    if not sec_path.is_file():
        raise BaselineError(f"Güvenlik test listesi eksik: {manifest.test_inventory.security_ids_file}")
    sec_lines = [line.strip() for line in sec_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(sec_lines) != manifest.test_inventory.security_count:
        raise BaselineError(
            f"Güvenlik test sayısı uyuşmuyor: beklenen {manifest.test_inventory.security_count}, "
            f"bulunan {len(sec_lines)}"
        )

    for entry in manifest.files:
        if from_git:
            actual_sha = hashlib.sha256(_read_git_blob(repo_root, expected_commit, entry.path)).hexdigest()
        else:
            target = repo_root / entry.path
            if not target.is_file():
                raise BaselineError(f"Eksik referans dosyası: {entry.path}")
            actual_sha = compute_file_sha256(target)
        if actual_sha != entry.sha256:
            raise BaselineError(
                f"SHA-256 uyuşmazlığı ({entry.path}): beklenen {entry.sha256}, bulunan {actual_sha}"
            )


def write_baseline_manifest(manifest: BaselineManifest, dest: Path) -> None:
    """Write a ``BaselineManifest`` as canonical indented JSON."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def load_baseline_manifest(path: Path) -> BaselineManifest:
    """Load a ``BaselineManifest`` from JSON."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BaselineError(f"Baseline manifest okunamadı: {path}") from exc
    return BaselineManifest.model_validate(raw)


__all__ = [
    "V1_ADR_IDS",
    "V1_BASELINE_FILES",
    "V1_REFERENCE_COMMIT",
    "BaselineError",
    "BaselineFileEntry",
    "BaselineManifest",
    "BaselineTestInventory",
    "build_baseline_manifest",
    "compute_file_sha256",
    "load_baseline_manifest",
    "verify_baseline_manifest",
    "write_baseline_manifest",
]
