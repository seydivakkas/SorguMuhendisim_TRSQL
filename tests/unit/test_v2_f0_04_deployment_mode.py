"""Tests for V2/F0.04 — Development vs. Production deployment mode separation."""

from __future__ import annotations

import pytest

from backend.core import (
    ConfigError,
    DeploymentMode,
    ModelSettings,
    RoutingSettings,
    Settings,
    ValidationSettings,
    resolve_deployment_mode,
    validate_runtime_config,
)


def test_v2_f0_04_dev_and_test_modes_allow_fake_fixture() -> None:
    """V2-T-F0.04-01: Explicit dev/test mode starts cleanly with fake adapter."""
    assert resolve_deployment_mode({"TRSQL_ENV": "development"}) is DeploymentMode.DEVELOPMENT
    assert resolve_deployment_mode({"TRSQL_ENV": "dev"}) is DeploymentMode.DEVELOPMENT
    assert resolve_deployment_mode({"TRSQL_ENV": "test"}) is DeploymentMode.TEST

    dev_settings = Settings(
        deployment_mode=DeploymentMode.DEVELOPMENT,
        model=ModelSettings(adapter="fake"),
    )
    resolved = validate_runtime_config(
        dev_settings,
        env={"TRSQL_ENV": "development"},
        has_ownership_map=False,
        has_auth_provider=False,
    )
    assert resolved is DeploymentMode.DEVELOPMENT


def test_v2_f0_04_production_defaults_fail_closed_on_fake_or_missing_security() -> None:
    """V2-T-F0.04-02: Unset mode defaults to production and blocks fake/missing security config."""
    assert resolve_deployment_mode({}) is DeploymentMode.PRODUCTION

    with pytest.raises(ConfigError, match="Geçersiz TRSQL_ENV"):
        resolve_deployment_mode({"TRSQL_ENV": "staging-unknown"})

    prod_env = {
        "TRSQL_MODEL_PATH": "models/weights/hati.gguf",
        "TRSQL_EMBEDDING_MODEL_PATH": "models/weights/bge-m3-q8_0.gguf",
        "TRSQL_PG_DSN": "postgresql://reader@localhost/db",
    }
    valid_prod = Settings(
        offline=True,
        deployment_mode=DeploymentMode.PRODUCTION,
        model=ModelSettings(adapter="llama_cpp"),
        validation=ValidationSettings(fail_closed_input_guard=True),
        routing=RoutingSettings(grammar_constrained=False),
    )
    assert (
        validate_runtime_config(
            valid_prod,
            env=prod_env,
            has_ownership_map=True,
            has_auth_provider=True,
            required_secret_envs=("TRSQL_PG_DSN",),
        )
        is DeploymentMode.PRODUCTION
    )

    # Fake adapter rejected in production
    fake_prod = valid_prod.model_copy(update={"model": ModelSettings(adapter="fake")})
    with pytest.raises(ConfigError, match="sahte model adaptörü"):
        validate_runtime_config(
            fake_prod,
            env=prod_env,
            has_ownership_map=True,
            has_auth_provider=True,
        )

    # Missing fail_closed_input_guard rejected in production
    weak_guard = valid_prod.model_copy(
        update={"validation": ValidationSettings(fail_closed_input_guard=False)}
    )
    with pytest.raises(ConfigError, match="fail_closed_input_guard"):
        validate_runtime_config(
            weak_guard,
            env=prod_env,
            has_ownership_map=True,
            has_auth_provider=True,
        )

    # Missing ownership map rejected in production
    with pytest.raises(ConfigError, match="sahiplik haritası"):
        validate_runtime_config(
            valid_prod,
            env=prod_env,
            has_ownership_map=False,
            has_auth_provider=True,
        )

    # Missing required secret env var rejected in production
    with pytest.raises(ConfigError, match="TRSQL_PG_DSN"):
        validate_runtime_config(
            valid_prod,
            env={k: v for k, v in prod_env.items() if k != "TRSQL_PG_DSN"},
            has_ownership_map=True,
            has_auth_provider=True,
            required_secret_envs=("TRSQL_PG_DSN",),
        )
