from __future__ import annotations

import pytest

from backend.core.config import DeploymentMode, ModelSettings, Settings, validate_runtime_config
from backend.core.errors import ConfigError
from backend.model_engine.fixed_core import FIXED_GGUF_SHA256
from backend.model_engine.registry import create_model_adapter


def test_fixed_core_rejects_fake() -> None:
    with pytest.raises(ConfigError, match="Fixed Core"):
        create_model_adapter(ModelSettings(fixed_core=True, adapter="fake"))


def test_fixed_core_rejects_hash_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRSQL_MODEL_PATH", "model.gguf")
    monkeypatch.setenv("TRSQL_MODEL_PATH_SHA256", "b" * 64)
    with pytest.raises(ConfigError, match="SHA-256"):
        create_model_adapter(ModelSettings(fixed_core=True, adapter="llama_cpp"))
    assert len(FIXED_GGUF_SHA256) == 64


def test_fixed_core_rejects_sqlite_even_in_dev() -> None:
    settings = Settings(model=ModelSettings(fixed_core=True, adapter="llama_cpp"))
    with pytest.raises(ConfigError, match="PostgreSQL"):
        validate_runtime_config(
            settings, mode=DeploymentMode.DEVELOPMENT, env={"TRSQL_DB_DIALECT": "sqlite"}
        )
