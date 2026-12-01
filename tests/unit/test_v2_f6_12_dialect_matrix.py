"""Tests for V2/F6.12 new dialect capability decision protocol."""

from __future__ import annotations

import pytest

from backend.core import AuthorizationError
from backend.database_adapters import (
    DEFAULT_DIALECT_CAPABILITY_MATRIX,
    RuntimeAdapterRegistry,
)


def test_v2_t_f6_12_01_every_candidate_dialect_has_evidenced_decision() -> None:
    """V2-T-F6.12-01: Postgres, SQLite, MySQL, DuckDB, and MSSQL all have documented decisions."""
    for name in ("postgres", "sqlite", "mysql", "duckdb", "mssql"):
        row = DEFAULT_DIALECT_CAPABILITY_MATRIX.get(name)
        assert row is not None
        assert row.driver_package
        assert row.license_name
        assert row.rationale


def test_v2_t_f6_12_02_unapproved_adapters_cannot_enter_runtime() -> None:
    """V2-T-F6.12-02: Deferred/unapproved engines (mysql, duckdb, mssql) are blocked at runtime."""
    registry = RuntimeAdapterRegistry()
    registry.register("postgres", object())
    assert registry.resolve("postgres") is not None

    for unapproved in ("mysql", "duckdb", "mssql", "oracle"):
        with pytest.raises(AuthorizationError):
            registry.register(unapproved, object())
        with pytest.raises(AuthorizationError):
            registry.resolve(unapproved)
