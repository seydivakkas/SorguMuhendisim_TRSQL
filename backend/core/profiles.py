"""ADR-aligned runtime profiles for TRSQL 2.0 (V2/F0.03, ADR-0012, ADR-0016)."""

from __future__ import annotations

import tomllib
from enum import StrEnum
from pathlib import Path

from pydantic import Field, ValidationError, model_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError

_ALLOWED_MODEL_CONTEXTS: dict[str, tuple[int, ...]] = {
    "hati-glint-sql-9b": (5120,),
    "xiyansql-qwencoder-7b": (8192,),
}

_ALLOWED_MODEL_QUANTIZATIONS: dict[str, tuple[str, ...]] = {
    "hati-glint-sql-9b": ("Q4_K_M",),
    "xiyansql-qwencoder-7b": ("Q5_K_M",),
}


class ProfileKind(StrEnum):
    PRODUCTION = "production"
    RESEARCH = "research"


class RuntimeProfile(Contract):
    """Typed runtime profile enforcing ADR-0012 and ADR-0016 bounds."""

    profile_id: str = Field(min_length=1)
    kind: ProfileKind = ProfileKind.PRODUCTION
    model_key: str = Field(min_length=1)
    quantization: str = Field(min_length=1)
    context_length: int = Field(gt=0)
    kv_cache_type: str = "q8_0"
    flash_attn: bool = True
    thinking_threshold: float = Field(ge=0.0, le=1.0)
    vote_candidates: int = Field(ge=1, le=5)
    vote_threshold: float = Field(ge=0.0, le=1.0)
    max_attempts: int = Field(default=3, ge=1, le=5)
    grammar_constrained: bool = False
    vram_budget_mib: int = Field(default=6800, gt=0)
    seed: int = Field(default=42, ge=0)

    @model_validator(mode="after")
    def _validate_adr_compliance(self) -> RuntimeProfile:
        if self.grammar_constrained:
            raise ValueError(
                "ADR-0016: GBNF (grammar_constrained=true) üretim ve araştırma profillerinde kapalıdır."
            )

        allowed_ctx = _ALLOWED_MODEL_CONTEXTS.get(self.model_key)
        if allowed_ctx is not None and self.context_length not in allowed_ctx:
            raise ValueError(
                f"ADR-0012: '{self.model_key}' için uyumsuz bağlam uzunluğu "
                f"({self.context_length}); izin verilen: {allowed_ctx}."
            )

        allowed_quant = _ALLOWED_MODEL_QUANTIZATIONS.get(self.model_key)
        if allowed_quant is not None and self.quantization not in allowed_quant:
            raise ValueError(
                f"ADR-0012: '{self.model_key}' için uyumsuz nicemleme "
                f"({self.quantization}); izin verilen: {allowed_quant}."
            )

        if self.kind is ProfileKind.PRODUCTION:
            if self.context_length < 5120:
                raise ValueError("Üretim profilinde bağlam uzunluğu en az 5120 olmalıdır.")
            if self.vote_candidates != 1:
                raise ValueError(
                    "ADR-0016: Üretim profillerinde çoklu oylama (vote_candidates > 1) kabul edilmez."
                )
            if self.max_attempts > 3:
                raise ValueError("ADR-0016: Üretim profillerinde max_attempts en fazla 3 olabilir.")
        elif self.vote_candidates > 2:
            raise ValueError("ADR-0016: Araştırma profillerinde vote_candidates en fazla 2 olabilir.")

        return self


def load_runtime_profile(path: str | Path) -> RuntimeProfile:
    """Load and validate a ``RuntimeProfile`` from a TOML file."""
    target = Path(path)
    try:
        raw = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Çalışma profili okunamadı: {target}") from exc
    try:
        return RuntimeProfile.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"Geçersiz çalışma profili ({target.name}): {exc}") from exc


def load_runtime_profiles(directory: str | Path) -> dict[str, RuntimeProfile]:
    """Load all ``*.toml`` runtime profiles from ``directory`` keyed by ``profile_id``."""
    root = Path(directory)
    if not root.is_dir():
        raise ConfigError(f"Profil klasörü bulunamadı: {root}")
    profiles: dict[str, RuntimeProfile] = {}
    for file_path in sorted(root.glob("*.toml")):
        profile = load_runtime_profile(file_path)
        if profile.profile_id in profiles:
            raise ConfigError(f"Tekrarlanan profile_id: {profile.profile_id}")
        profiles[profile.profile_id] = profile
    return profiles


__all__ = [
    "ProfileKind",
    "RuntimeProfile",
    "load_runtime_profile",
    "load_runtime_profiles",
]
