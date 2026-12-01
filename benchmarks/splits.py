"""DB-level disjoint train/dev/calibration/holdout split manifest (V2/F10.03)."""

from __future__ import annotations

import tomllib
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class SplitRole(StrEnum):
    TRAIN = "train"
    DEV = "dev"
    CALIBRATION = "calibration"
    HOLDOUT = "holdout"


class TuningPurpose(StrEnum):
    RAG_EXAMPLES = "rag_examples"
    THRESHOLD_CALIBRATION = "threshold_calibration"
    MODEL_TRAINING = "model_training"
    FINAL_EVALUATION = "final_evaluation"


class SplitLeakageError(ValueError):
    """Raised when DB/schema/question splits overlap or holdout/eval data enters tuning."""


class SplitEntry(BaseModel):
    """Single dataset split with pinned DB/schema identity and tuning permissions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    split: SplitRole
    db_id: str = Field(min_length=1)
    schema_family: str = Field(min_length=1)
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    dataset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    question_id_prefix: str = Field(min_length=1)
    question_ids: tuple[str, ...] = ()
    allow_rag_tuning: bool = False
    allow_threshold_tuning: bool = False
    allow_training: bool = False

    @model_validator(mode="after")
    def _enforce_holdout_and_dev_locks(self) -> SplitEntry:
        if self.split is SplitRole.HOLDOUT and (
            self.allow_rag_tuning or self.allow_threshold_tuning or self.allow_training
        ):
            raise ValueError("Holdout bölümü RAG, eşik ayarı veya eğitim için kullanılamaz.")
        if self.split is SplitRole.DEV and self.allow_training:
            raise ValueError("Dev değerlendirme bölümü eğitim için kullanılamaz.")
        return self


class SplitManifest(BaseModel):
    """Locked dataset split manifest enforcing pairwise DB-level disjointness."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    manifest_id: str = Field(min_length=1)
    schema_version: int = 1
    splits: tuple[SplitEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_disjointness(self) -> SplitManifest:
        seen_roles: set[SplitRole] = set()
        seen_dbs: set[str] = set()
        seen_schemas: set[str] = set()
        seen_prefixes: set[str] = set()
        seen_qids: set[str] = set()

        for entry in self.splits:
            if entry.split in seen_roles:
                raise ValueError(f"Tekrarlanan bölüm rolü: {entry.split.value}")
            seen_roles.add(entry.split)

            db_norm = entry.db_id.strip().lower()
            if db_norm in seen_dbs:
                raise ValueError(f"Bölümler arası DB çakışması (disjoint ihlali): {entry.db_id}")
            seen_dbs.add(db_norm)

            if entry.schema_hash in seen_schemas:
                raise ValueError(f"Bölümler arası şema hash çakışması: {entry.schema_hash}")
            seen_schemas.add(entry.schema_hash)

            prefix_norm = entry.question_id_prefix.strip().lower()
            if prefix_norm in seen_prefixes:
                raise ValueError(f"Bölümler arası soru ön eki çakışması: {entry.question_id_prefix}")
            seen_prefixes.add(prefix_norm)

            for qid in entry.question_ids:
                if qid in seen_qids:
                    raise ValueError(f"Bölümler arası soru kimliği çakışması: {qid}")
                seen_qids.add(qid)
        return self

    def get(self, split: SplitRole) -> SplitEntry:
        for entry in self.splits:
            if entry.split is split:
                return entry
        raise SplitLeakageError(f"Manifestte bölüm bulunamadı: {split.value}")


def load_split_manifest(path: str | Path) -> SplitManifest:
    """Load and validate a ``SplitManifest`` from TOML."""
    target = Path(path)
    try:
        raw = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise SplitLeakageError(f"Split manifest okunamadı: {target}") from exc
    try:
        return SplitManifest.model_validate(raw)
    except ValidationError as exc:
        raise SplitLeakageError(f"Geçersiz split manifest ({target.name}): {exc}") from exc


def assert_tuning_allowed(
    manifest: SplitManifest,
    split: SplitRole,
    purpose: TuningPurpose,
) -> None:
    """Block RAG, threshold calibration, or training access on protected holdout/eval splits."""
    entry = manifest.get(split)
    if purpose is TuningPurpose.FINAL_EVALUATION:
        return
    if purpose is TuningPurpose.RAG_EXAMPLES and not entry.allow_rag_tuning:
        raise SplitLeakageError(
            f"Veri sızıntısı engeli: '{split.value}' bölümü RAG örnek/kural ayarına giremez."
        )
    if purpose is TuningPurpose.THRESHOLD_CALIBRATION and not entry.allow_threshold_tuning:
        raise SplitLeakageError(f"Veri sızıntısı engeli: '{split.value}' bölümü eşik kalibrasyonuna giremez.")
    if purpose is TuningPurpose.MODEL_TRAINING and not entry.allow_training:
        raise SplitLeakageError(f"Veri sızıntısı engeli: '{split.value}' bölümü model eğitimine giremez.")


__all__ = [
    "SplitEntry",
    "SplitLeakageError",
    "SplitManifest",
    "SplitRole",
    "TuningPurpose",
    "assert_tuning_allowed",
    "load_split_manifest",
]
