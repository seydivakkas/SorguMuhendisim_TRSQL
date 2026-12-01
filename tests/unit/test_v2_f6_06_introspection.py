"""Tests for V2/F6.06 — SchemaSnapshotV2 qualified names and fail-closed introspection."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core.contracts import (
    AuthContext,
    ColumnInfo,
    Dialect,
    ExecutionResult,
    SchemaSnapshot,
    TableInfo,
)
from backend.core.errors import ExecutionError
from backend.database_adapters import capture_schema_snapshot_v2


class _DualSchemaAdapter:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    def introspect(self) -> SchemaSnapshot:
        if self._fail:
            raise RuntimeError("catalog query failed")
        return SchemaSnapshot(
            dialect=Dialect.POSTGRES,
            tables=(
                TableInfo(
                    name="sales.orders",
                    schema_name="sales",
                    columns=(ColumnInfo(name="order_id", data_type="integer", is_primary_key=True),),
                ),
                TableInfo(
                    name="archive.orders",
                    schema_name="archive",
                    columns=(ColumnInfo(name="order_id", data_type="integer", is_primary_key=True),),
                ),
            ),
        )

    def execute(self, query: object) -> ExecutionResult:  # pragma: no cover
        raise NotImplementedError


def test_v2_f6_06_separates_same_named_tables_and_excludes_time_from_hash() -> None:
    """V2-T-F6.06-01: Two schemas with same table name stay separated; hash ignores captured_at."""
    adapter = _DualSchemaAdapter()
    s1 = capture_schema_snapshot_v2(
        adapter,  # type: ignore[arg-type]
        connection_id="pg-main",
        tenant_id="t-demo",
        now=lambda: datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
    )
    s2 = capture_schema_snapshot_v2(
        adapter,  # type: ignore[arg-type]
        connection_id="pg-main",
        tenant_id="t-demo",
        now=lambda: datetime(2026, 12, 1, 11, 0, tzinfo=UTC),
    )

    assert [t.qualified_name for t in s1.tables] == ["archive.orders", "sales.orders"]
    assert s1.table("sales.orders") is not None
    assert s1.table("archive.orders") is not None
    assert s1.table("orders") is None  # ambiguous unqualified name is not guessed
    assert s1.schema_hash == s2.schema_hash


def test_v2_f6_06_metadata_error_raises_instead_of_stale_fallback() -> None:
    """V2-T-F6.06-02: Introspection failure raises ExecutionError without stale snapshot fallback."""
    with pytest.raises(ExecutionError, match="Şema meta verisi okunamadı"):
        capture_schema_snapshot_v2(
            _DualSchemaAdapter(fail=True),  # type: ignore[arg-type]
            connection_id="pg-main",
            tenant_id="t-demo",
        )
    # Keep AuthContext import used cleanly if needed in extended checks
    assert AuthContext.__name__ == "AuthContext"
