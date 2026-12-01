"""Tests for V2/F6.01 — Tenant-isolated ConnectionRegistry."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.core.contracts import ConnectionDescriptor, Dialect
from backend.core.errors import AuthorizationError, ConfigError
from backend.database_adapters import SQLiteAdapter
from backend.orchestration import ConnectionRegistry


def _make_sqlite_db(path: Path, table_name: str) -> SQLiteAdapter:
    conn = sqlite3.connect(path)
    conn.execute(f"CREATE TABLE {table_name} (id INTEGER PRIMARY KEY, val TEXT)")
    conn.commit()
    conn.close()
    return SQLiteAdapter(path)


def test_v2_f6_01_selects_distinct_adapters_for_two_dbs(tmp_path: Path) -> None:
    """V2-T-F6.01-01: Two registered DBs resolve to distinct isolated adapters."""
    db_a = tmp_path / "a.sqlite"
    db_b = tmp_path / "b.sqlite"
    adapter_a = _make_sqlite_db(db_a, "alpha_items")
    adapter_b = _make_sqlite_db(db_b, "beta_items")

    reg = ConnectionRegistry()
    reg.register(
        ConnectionDescriptor(
            connection_id="conn-a",
            tenant_id="tenant-1",
            dialect=Dialect.SQLITE,
            secret_ref="TRSQL_DB_A",  # noqa: S106
        ),
        lambda _desc: adapter_a,
    )
    reg.register(
        ConnectionDescriptor(
            connection_id="conn-b",
            tenant_id="tenant-1",
            dialect=Dialect.SQLITE,
            secret_ref="TRSQL_DB_B",  # noqa: S106
        ),
        lambda _desc: adapter_b,
    )

    resolved_a = reg.resolve("tenant-1", "conn-a")
    resolved_b = reg.resolve("tenant-1", "conn-b")
    assert resolved_a is adapter_a
    assert resolved_b is adapter_b
    assert resolved_a.introspect().table_names == frozenset({"alpha_items"})
    assert resolved_b.introspect().table_names == frozenset({"beta_items"})


def test_v2_f6_01_unknown_id_wrong_tenant_and_plaintext_dsn_rejected(tmp_path: Path) -> None:
    """V2-T-F6.01-02: Unknown connection ID never falls back; plaintext DSN is rejected."""
    adapter_a = _make_sqlite_db(tmp_path / "a.sqlite", "alpha_items")
    reg = ConnectionRegistry()
    desc = ConnectionDescriptor(
        connection_id="conn-a",
        tenant_id="tenant-1",
        dialect=Dialect.SQLITE,
        secret_ref="TRSQL_DB_A",  # noqa: S106
    )
    reg.register(desc, lambda _d: adapter_a)

    # Duplicate registration rejected
    with pytest.raises(ConfigError, match="zaten kayıtlı"):
        reg.register(desc, lambda _d: adapter_a)

    # Unknown connection ID does not fall back to conn-a
    with pytest.raises(AuthorizationError, match="Bilinmeyen veya yetkisiz"):
        reg.resolve("tenant-1", "conn-unknown")

    # Cross-tenant access rejected
    with pytest.raises(AuthorizationError, match="Bilinmeyen veya yetkisiz"):
        reg.resolve("tenant-2", "conn-a")

    # Plaintext DSN rejected by descriptor
    with pytest.raises(ValueError, match="düz metin DSN"):
        ConnectionDescriptor(
            connection_id="conn-pg",
            tenant_id="tenant-1",
            dialect=Dialect.POSTGRES,
            secret_ref="postgresql://user:pass@localhost/db",  # noqa: S106
        )
