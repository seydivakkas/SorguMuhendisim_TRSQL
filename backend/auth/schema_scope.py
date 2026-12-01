"""RBAC-scoped SchemaSnapshotV2 discovery hiding unauthorized tables, columns, and FKs (V2/F6.09)."""

from __future__ import annotations

import hashlib

from backend.auth.tenant import compute_policy_hash
from backend.core import (
    AuthContext,
    QualifiedTable,
    SchemaSnapshotV2,
    ScopedSchemaRef,
    compute_schema_hash_v2,
)
from backend.core.errors import AuthorizationError


def _table_allowed(tbl: QualifiedTable, allowed_tables: frozenset[str]) -> bool:
    q = tbl.qualified_name.lower()
    b = tbl.table_name.lower()
    return q in allowed_tables or b in allowed_tables


def _ref_table_allowed(
    ref_table: str,
    visible_qualified: set[str],
    visible_base: set[str],
) -> bool:
    ref = ref_table.strip().lower()
    return ref in visible_qualified or ref in visible_base


def scope_schema_v2(
    snapshot: SchemaSnapshotV2,
    auth: AuthContext,
) -> ScopedSchemaRef:
    """Filter ``snapshot`` to objects permitted for ``auth``; strip forbidden FK endpoints."""
    if snapshot.tenant_id != auth.tenant_id:
        raise AuthorizationError("Şema görünümü kiracı kimliği ile uyuşmuyor.")

    allowed_tables = frozenset(t.strip().lower() for t in auth.allowed_tables if t.strip())
    denied_cols = frozenset(c.strip().lower() for c in auth.denied_columns if c.strip())

    candidate_tables = [t for t in snapshot.tables if _table_allowed(t, allowed_tables)]
    visible_qualified = {t.qualified_name.lower() for t in candidate_tables}
    visible_base = {t.table_name.lower() for t in candidate_tables}

    scoped_tables: list[QualifiedTable] = []
    for tbl in candidate_tables:
        qname = tbl.qualified_name.lower()
        bname = tbl.table_name.lower()
        kept_cols = tuple(
            col
            for col in tbl.columns
            if f"{qname}.{col.name.lower()}" not in denied_cols
            and f"{bname}.{col.name.lower()}" not in denied_cols
        )
        kept_col_names = {c.name.lower() for c in kept_cols}

        kept_uniques = tuple(
            uc for uc in tbl.unique_constraints if all(col.lower() in kept_col_names for col in uc.columns)
        )
        kept_fks = tuple(
            fk
            for fk in tbl.grouped_foreign_keys
            if _ref_table_allowed(fk.ref_table, visible_qualified, visible_base)
            and all(col.lower() in kept_col_names for col in fk.columns)
            and all(f"{fk.ref_table.lower()}.{rc.lower()}" not in denied_cols for rc in fk.ref_columns)
        )
        scoped_tables.append(
            QualifiedTable(
                schema_name=tbl.schema_name,
                table_name=tbl.table_name,
                qualified_name=tbl.qualified_name,
                columns=kept_cols,
                unique_constraints=kept_uniques,
                grouped_foreign_keys=kept_fks,
            )
        )

    ordered_tables = tuple(sorted(scoped_tables, key=lambda t: t.qualified_name.lower()))
    scoped_schema_hash = compute_schema_hash_v2(snapshot.dialect, ordered_tables)
    policy_hash = compute_policy_hash(auth)
    scope_hash = hashlib.sha256(
        f"{snapshot.connection_id}:{snapshot.tenant_id}:{scoped_schema_hash}:{policy_hash}".encode()
    ).hexdigest()

    return ScopedSchemaRef(
        connection_id=snapshot.connection_id,
        tenant_id=snapshot.tenant_id,
        dialect=snapshot.dialect,
        schema_hash=scoped_schema_hash,
        policy_hash=policy_hash,
        scope_hash=scope_hash,
        tables=ordered_tables,
        captured_at=snapshot.captured_at,
    )


__all__ = ["ScopedSchemaRef", "scope_schema_v2"]
