"""Verified local model and dataset asset manifests (V2/F0.07, ADR-0002, ADR-0009)."""

from __future__ import annotations

import hashlib
import tomllib
from enum import StrEnum
from pathlib import Path, PureWindowsPath

from pydantic import Field, ValidationError, model_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class AssetKind(StrEnum):
    MODEL = "model"
    EMBEDDING = "embedding"
    DATASET = "dataset"


class AssetUsage(StrEnum):
    INFERENCE = "inference"
    EVALUATION_ONLY = "evaluation_only"
    TRAINING = "training"


def _is_non_commercial_license(license_name: str) -> bool:
    lic = license_name.strip().lower()
    return "cc-by-nc" in lic or "non-commercial" in lic or "qwen-research" in lic or lic.endswith("-nc")


class AssetEntry(Contract):
    """Single pinned model or dataset asset entry."""

    asset_id: str = Field(min_length=1)
    kind: AssetKind
    source_repo: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    license: str = Field(min_length=1)
    allowed_usages: tuple[AssetUsage, ...] = Field(min_length=1)
    commercial_allowed: bool
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(gt=0)
    local_path: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_policy_and_path(self) -> AssetEntry:
        posix = Path(self.local_path)
        win = PureWindowsPath(self.local_path)
        if posix.is_absolute() or win.is_absolute() or win.drive or ".." in posix.parts:
            raise ValueError(f"Varlık yolu yalnızca depo içi göreli yol olabilir: {self.local_path!r}")
        if _is_non_commercial_license(self.license):
            if self.commercial_allowed:
                raise ValueError(
                    f"Ticari olmayan lisans ({self.license}) için commercial_allowed=true olamaz."
                )
            if AssetUsage.TRAINING in self.allowed_usages:
                raise ValueError(
                    f"ADR-0009: Ticari olmayan lisanslı varlık ({self.asset_id}) eğitim kullanımına açılamaz."
                )
        return self


class AssetManifest(Contract):
    """Collection of pinned model or dataset assets."""

    schema_version: int = 1
    assets: tuple[AssetEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> AssetManifest:
        seen: set[str] = set()
        for entry in self.assets:
            if entry.asset_id in seen:
                raise ValueError(f"Tekrarlanan asset_id: {entry.asset_id}")
            seen.add(entry.asset_id)
        return self

    def get(self, asset_id: str) -> AssetEntry:
        for entry in self.assets:
            if entry.asset_id == asset_id:
                return entry
        raise ConfigError(f"Manifest içinde varlık bulunamadı: {asset_id}")


def load_asset_manifest(path: str | Path) -> AssetManifest:
    """Load and validate an ``AssetManifest`` from TOML."""
    target = Path(path)
    try:
        raw = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Varlık manifesti okunamadı: {target}") from exc
    try:
        return AssetManifest.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"Geçersiz varlık manifesti ({target.name}): {exc}") from exc


def validate_asset_usage(entry: AssetEntry, requested_usage: AssetUsage) -> None:
    """Ensure ``requested_usage`` is permitted by the asset license and manifest policy."""
    if requested_usage is AssetUsage.TRAINING and _is_non_commercial_license(entry.license):
        raise ConfigError(
            f"ADR-0009: Ticari olmayan/kısıtlı lisanslı varlık ({entry.asset_id}, {entry.license}) "
            "eğitim amacıyla kullanılamaz."
        )
    if requested_usage not in entry.allowed_usages:
        raise ConfigError(
            f"Varlık ({entry.asset_id}) için izin verilmeyen kullanım talebi: {requested_usage.value}"
        )


def verify_asset_file(entry: AssetEntry, root: str | Path) -> Path:
    """Verify local file existence, exact byte size, and SHA-256 digest."""
    base = Path(root).resolve()
    target = (base / entry.local_path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ConfigError(f"Varlık yolu kök dizin dışına çıkamaz: {entry.local_path}") from exc
    if not target.is_file():
        raise ConfigError(f"Yerel varlık dosyası bulunamadı: {entry.local_path}")

    actual_size = target.stat().st_size
    if actual_size != entry.size_bytes:
        raise ConfigError(
            f"Boyut uyuşmazlığı ({entry.asset_id}): beklenen {entry.size_bytes} B, bulunan {actual_size} B"
        )

    hasher = hashlib.sha256()
    with target.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            hasher.update(chunk)
    actual_sha = hasher.hexdigest()
    if actual_sha != entry.sha256:
        raise ConfigError(
            f"SHA-256 uyuşmazlığı ({entry.asset_id}): beklenen {entry.sha256}, bulunan {actual_sha}"
        )
    return target


__all__ = [
    "AssetEntry",
    "AssetKind",
    "AssetManifest",
    "AssetUsage",
    "load_asset_manifest",
    "validate_asset_usage",
    "verify_asset_file",
]
