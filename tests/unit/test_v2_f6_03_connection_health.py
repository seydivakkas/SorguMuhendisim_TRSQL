"""Tests for V2/F6.03 — Connection health and read-only role verification."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from backend.core.contracts import Dialect
from backend.database_adapters import SQLiteAdapter, probe_connection_health


def test_v2_f6_03_read_only_role_is_ready(tmp_path: Path) -> None:
    """V2-T-F6.03-01: Reachable DB with verified read-only role reports ready=True."""
    db_file = tmp_path / "ro.sqlite"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE dealers (id INTEGER PRIMARY KEY, name TEXT)")
    conn.commit()
    conn.close()

    adapter = SQLiteAdapter(db_file)
    health = probe_connection_health(
        adapter,
        connection_id="demo-ro",
        dialect=Dialect.SQLITE,
        is_read_only_role=lambda: True,
        required_tables=("dealers",),
    )
    assert health.reachable is True
    assert health.read_only_verified is True
    assert health.schema_reachable is True
    assert health.ready is True


def test_v2_f6_03_write_capable_role_cannot_report_ready(tmp_path: Path) -> None:
    """V2-T-F6.03-02: Write-capable DB role fails readiness check."""
    db_file = tmp_path / "rw.sqlite"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE dealers (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()

    adapter = SQLiteAdapter(db_file)
    health = probe_connection_health(
        adapter,
        connection_id="pg-rw",
        dialect=Dialect.POSTGRES,
        is_read_only_role=lambda: False,
    )
    assert health.reachable is True
    assert health.read_only_verified is False
    assert health.ready is False
