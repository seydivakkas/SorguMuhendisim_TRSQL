"""Tests for V2/F6.04 — Secret reference resolution and masked logging."""

from __future__ import annotations

import pytest

from backend.core.errors import ConfigError
from backend.orchestration import SecretReference, mask_secret_in_text, resolve_secret_ref


def test_v2_f6_04_resolves_env_ref_and_masks_logged_secret() -> None:
    """V2-T-F6.04-01: Environment reference resolves cleanly and secrets are masked in logs."""
    ref = SecretReference(ref_name="TRSQL_PG_DSN")
    raw_dsn = "postgresql://nl2sql_reader:S3cr3tPass!@10.0.0.5:5432/erp"
    resolved = resolve_secret_ref(ref, environ={"TRSQL_PG_DSN": raw_dsn})
    assert resolved == raw_dsn

    masked = mask_secret_in_text(f"Bağlantı hatası: {resolved}", resolved_secret=resolved)
    assert "S3cr3tPass!" not in masked
    assert "10.0.0.5" not in masked or "***" in masked


def test_v2_f6_04_rejects_literal_dsn_and_missing_env() -> None:
    """V2-T-F6.04-02: Literal DSN in ref_name and unset env var are rejected."""
    with pytest.raises(ValueError, match="düz metin DSN"):
        SecretReference(ref_name="postgresql://user:pass@localhost:5432/db")

    ref = SecretReference(ref_name="TRSQL_MISSING_DSN")
    with pytest.raises(ConfigError, match="TRSQL_MISSING_DSN"):
        resolve_secret_ref(ref, environ={})
