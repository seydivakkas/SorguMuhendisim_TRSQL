"""Typed settings loaded from ``configs/*.toml``.

No secrets live in TOML files. Connection strings and keys come from
environment variables named in the config (``*_env`` fields).
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping, Sequence
from enum import StrEnum
from pathlib import Path

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class DeploymentMode(StrEnum):
    """Explicit runtime environment mode (V2/F0.04)."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class RetrySettings(Contract):
    max_attempts: int = Field(default=3, ge=1, le=5)
    """Total generation attempts, including the first (ADR-0006)."""


class ExecutionSettings(Contract):
    timeout_ms: int = Field(default=5000, gt=0, le=60_000)
    max_rows: int = Field(default=1000, gt=0, le=100_000)


class ValidationSettings(Contract):
    max_joins: int = Field(default=6, ge=0)
    max_explain_cost: float = Field(default=1_000_000.0, gt=0.0)
    max_explain_rows: int = Field(default=10_000_000, gt=0)
    fail_closed_input_guard: bool = False
    forbidden_functions: tuple[str, ...] = (
        "pg_sleep",
        "pg_read_file",
        "pg_ls_dir",
        "lo_import",
        "lo_export",
        "dblink",
        "load_extension",
        "readfile",
        "writefile",
    )


class ModelSettings(Contract):
    adapter: str = "fake"
    fixed_core: bool = False
    model_path_env: str = "TRSQL_MODEL_PATH"
    embedding_model_path_env: str = "TRSQL_EMBEDDING_MODEL_PATH"
    context_length: int = Field(default=4096, gt=0)
    vram_budget_mb: int = Field(default=6800, gt=0)
    """Net VRAM budget on the reference machine (RTX 4070 Laptop, 8 GB)."""
    kv_cache_type: str = "q8_0"
    flash_attn: bool = True
    n_gpu_layers: int = Field(default=-1, ge=-1)
    seed: int = Field(default=42, ge=0)


class RagSettings(Contract):
    bm25_weight: float = Field(default=0.5, ge=0.0)
    dense_weight: float = Field(default=0.5, ge=0.0)
    rrf_k: int = Field(default=60, gt=0)
    top_k_rules: int = Field(default=5, ge=0)
    top_k_examples: int = Field(default=3, ge=0)
    enable_schema_rag: bool = True
    enable_example_rag: bool = True
    enable_rule_rag: bool = True
    enable_value_linking: bool = True


class RoutingSettings(Contract):
    enabled: bool = True
    thinking_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    vote_candidates: int = Field(default=4, ge=1)
    vote_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    grammar_constrained: bool = False


class AuthSettings(Contract):
    rate_limit_per_minute: int = Field(default=60, gt=0)


class Settings(Contract):
    offline: bool = True
    """When True, no component may open outbound network connections (ADR-0002)."""
    deployment_mode: DeploymentMode = DeploymentMode.DEVELOPMENT
    retry: RetrySettings = RetrySettings()
    execution: ExecutionSettings = ExecutionSettings()
    validation: ValidationSettings = ValidationSettings()
    model: ModelSettings = ModelSettings()
    rag: RagSettings = RagSettings()
    routing: RoutingSettings = RoutingSettings()
    auth: AuthSettings = AuthSettings()


_DEV_ENV_ALIASES: dict[str, DeploymentMode] = {
    "dev": DeploymentMode.DEVELOPMENT,
    "development": DeploymentMode.DEVELOPMENT,
    "test": DeploymentMode.TEST,
    "testing": DeploymentMode.TEST,
    "prod": DeploymentMode.PRODUCTION,
    "production": DeploymentMode.PRODUCTION,
}


def resolve_deployment_mode(env: Mapping[str, str] | None = None) -> DeploymentMode:
    """Resolve deployment mode from ``TRSQL_ENV``; defaults fail-closed to PRODUCTION."""
    source = os.environ if env is None else env
    raw = (source.get("TRSQL_ENV") or source.get("TRSQL_DEPLOYMENT_MODE") or "").strip().lower()
    if not raw:
        return DeploymentMode.PRODUCTION
    resolved = _DEV_ENV_ALIASES.get(raw)
    if resolved is None:
        raise ConfigError(
            f"Geçersiz TRSQL_ENV değeri ({raw!r}); 'development', 'test' veya 'production' beklenir."
        )
    return resolved


def _is_env_var_name(name: str) -> bool:
    stripped = name.strip()
    return bool(stripped) and "/" not in stripped and "\\" not in stripped and "://" not in stripped


def validate_runtime_config(
    settings: Settings,
    *,
    mode: DeploymentMode | None = None,
    env: Mapping[str, str] | None = None,
    has_ownership_map: bool = False,
    has_auth_provider: bool = False,
    required_secret_envs: Sequence[str] = (),
) -> DeploymentMode:
    """Validate runtime configuration; production is fail-closed against fake/missing security."""
    source = os.environ if env is None else env
    effective_mode = resolve_deployment_mode(source) if mode is None else mode

    if not _is_env_var_name(settings.model.model_path_env):
        raise ConfigError(
            "model_path_env alanına ham dosya yolu/gizli değer yerine ortam değişkeni adı yazılmalıdır."
        )
    if not _is_env_var_name(settings.model.embedding_model_path_env):
        raise ConfigError(
            "embedding_model_path_env alanına ham dosya yolu yerine ortam değişkeni adı yazılmalıdır."
        )

    if settings.model.fixed_core:
        if settings.model.adapter != "llama_cpp" or not settings.offline:
            raise ConfigError("Fixed Core yalnız yerel llama_cpp kullanır.")
        if source.get("TRSQL_DB_DIALECT", "postgres").strip().lower() != "postgres":
            raise ConfigError("Fixed Core yalnız PostgreSQL kullanır.")
        if not source.get("TRSQL_PG_DSN", "").strip():
            raise ConfigError("Fixed Core PostgreSQL bağlantısı eksik.")
        if source.get("TRSQL_PIPELINE", "hybrid").strip().lower() != "hybrid":
            raise ConfigError("Fixed Core tek hybrid pipeline kullanır.")
        if settings.retry.max_attempts != 3 or settings.routing.vote_candidates != 1:
            raise ConfigError("Fixed Core: üç toplam deneme, tek aday zorunlu.")
        if not settings.validation.fail_closed_input_guard:
            raise ConfigError("Fixed Core güvenlik kontrolü kapatılamaz.")

    if effective_mode in (DeploymentMode.DEVELOPMENT, DeploymentMode.TEST):
        return effective_mode

    if not settings.offline:
        raise ConfigError("Üretim modunda offline=true zorunludur (ADR-0002).")
    if settings.model.adapter.strip().lower() == "fake":
        raise ConfigError("Üretim modunda sahte model adaptörü ('fake') kullanılamaz.")
    if not settings.validation.fail_closed_input_guard:
        raise ConfigError("Üretim modunda fail_closed_input_guard=true zorunludur.")
    if settings.routing.grammar_constrained:
        raise ConfigError("Üretim modunda grammar_constrained=false olmalıdır (ADR-0016).")

    if not (source.get(settings.model.model_path_env) or "").strip():
        raise ConfigError(
            f"Üretim modunda gerekli model ortam değişkeni eksik: {settings.model.model_path_env}"
        )

    needs_embedding = (
        settings.rag.enable_schema_rag or settings.rag.enable_example_rag or settings.rag.enable_rule_rag
    )
    if (
        needs_embedding
        and not settings.model.fixed_core
        and not (source.get(settings.model.embedding_model_path_env) or "").strip()
    ):
        raise ConfigError(
            "Üretim modunda gerekli gömme modeli ortam değişkeni eksik: "
            f"{settings.model.embedding_model_path_env}"
        )

    for var_name in required_secret_envs:
        if not _is_env_var_name(var_name):
            raise ConfigError(f"Geçersiz ortam değişkeni referansı: {var_name!r}")
        if not (source.get(var_name) or "").strip():
            raise ConfigError(f"Üretim modunda gerekli gizli ortam değişkeni eksik: {var_name}")

    if not has_ownership_map:
        raise ConfigError("Üretim modunda bağlantı sahiplik haritası (connection_owners) zorunludur.")
    if not has_auth_provider:
        raise ConfigError("Üretim modunda doğrulanmış kimlik sağlayıcı (OIDC/JWKS) zorunludur.")

    return effective_mode


def load_settings(path: str | Path) -> Settings:
    p = Path(path)
    try:
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"config could not be read: {p}") from exc
    return Settings.model_validate(data)
