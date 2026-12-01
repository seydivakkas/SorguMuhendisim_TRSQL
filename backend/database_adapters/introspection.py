"""Versioned, schema-qualified SchemaSnapshotV2 introspection (V2/F6.06)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime

from backend.core import (
    ForeignKey,
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    UniqueConstraintSpec,
    compute_schema_hash_v2,
)
from backend.core.errors import ExecutionError
from backend.core.ports import DatabaseAdapter


def _group_simple_fks(table_name: str, fks: tuple[ForeignKey, ...]) -> tuple[GroupedForeignKey, ...]:
    return tuple(
        GroupedForeignKey(
            constraint_name=f"fk_{table_name}_{idx}_{fk.column}",
            columns=(fk.column,),
            ref_table=fk.ref_table,
            ref_columns=(fk.ref_column,),
        )
        for idx, fk in enumerate(fks, start=1)
    )


def capture_schema_snapshot_v2(
    adapter: DatabaseAdapter,
    *,
    connection_id: str,
    tenant_id: str,
    unique_constraints_by_table: Mapping[str, tuple[UniqueConstraintSpec, ...]] | None = None,
    grouped_fks_by_table: Mapping[str, tuple[GroupedForeignKey, ...]] | None = None,
    now: Callable[[], datetime] | None = None,
) -> SchemaSnapshotV2:
    """Introspect live schema into ``SchemaSnapshotV2``; never silently reuse a stale snapshot."""
    try:
        base = adapter.introspect()
    except Exception as exc:
        raise ExecutionError("Şema meta verisi okunamadı; eski önbellekle devam edilmez.") from exc

    u_map = {k.lower(): v for k, v in (unique_constraints_by_table or {}).items()}
    fk_map = {k.lower(): v for k, v in (grouped_fks_by_table or {}).items()}

    qualified_tables: list[QualifiedTable] = []
    for tbl in base.tables:
        qname = tbl.qualified_name
        schema_name = tbl.resolved_schema
        base_name = tbl.unqualified_name
        grouped = (
            fk_map.get(qname.lower())
            or fk_map.get(base_name)
            or _group_simple_fks(base_name, tbl.foreign_keys)
        )
        uniques = u_map.get(qname.lower()) or u_map.get(base_name) or ()
        qualified_tables.append(
            QualifiedTable(
                schema_name=schema_name,
                table_name=base_name,
                qualified_name=qname,
                columns=tbl.columns,
                unique_constraints=uniques,
                grouped_foreign_keys=grouped,
            )
        )

    ordered = tuple(sorted(qualified_tables, key=lambda t: t.qualified_name.lower()))
    schema_hash = compute_schema_hash_v2(base.dialect, ordered)
    captured_at = now() if now is not None else datetime.now(UTC)
    return SchemaSnapshotV2(
        connection_id=connection_id,
        tenant_id=tenant_id,
        dialect=base.dialect,
        tables=ordered,
        schema_hash=schema_hash,
        captured_at=captured_at,
    )


__all__ = [
    "GroupedForeignKey",
    "QualifiedTable",
    "SchemaSnapshotV2",
    "UniqueConstraintSpec",
    "capture_schema_snapshot_v2",
    "compute_schema_hash_v2",
]
