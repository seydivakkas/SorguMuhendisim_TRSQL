"""Shared V2 schema contracts across core, database_adapters, auth, and schema_intelligence."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime

from pydantic import Field

from backend.core.contracts import ColumnInfo, Contract, Dialect


class GroupedForeignKey(Contract):
    """Composite-safe foreign key grouping one or more column pairs."""

    constraint_name: str = Field(min_length=1)
    columns: tuple[str, ...] = Field(min_length=1)
    ref_table: str = Field(min_length=1)
    ref_columns: tuple[str, ...] = Field(min_length=1)


class UniqueConstraintSpec(Contract):
    """Unique constraint metadata over one or more columns."""

    constraint_name: str = Field(min_length=1)
    columns: tuple[str, ...] = Field(min_length=1)


class QualifiedTable(Contract):
    """Schema-qualified table descriptor with types, PK, unique, and grouped FKs."""

    schema_name: str | None = None
    table_name: str = Field(min_length=1)
    qualified_name: str = Field(min_length=1)
    columns: tuple[ColumnInfo, ...]
    unique_constraints: tuple[UniqueConstraintSpec, ...] = ()
    grouped_foreign_keys: tuple[GroupedForeignKey, ...] = ()


class SchemaSnapshotV2(Contract):
    """Canonical schema snapshot with deterministic ``schema_hash`` excluding ``captured_at``."""

    connection_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    dialect: Dialect
    tables: tuple[QualifiedTable, ...]
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    captured_at: datetime

    def table(self, qualified_or_name: str) -> QualifiedTable | None:
        target = qualified_or_name.strip().lower()
        exact = next((t for t in self.tables if t.qualified_name.lower() == target), None)
        if exact is not None:
            return exact
        matches = [t for t in self.tables if t.table_name.lower() == target]
        return matches[0] if len(matches) == 1 else None


class ScopedSchemaRef(Contract):
    """RBAC-filtered schema projection with policy and scope hashes (V2/F6.09)."""

    connection_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    dialect: Dialect
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    tables: tuple[QualifiedTable, ...]
    captured_at: datetime


class ApprovedTermNote(Contract):
    """Approved glossary metadata note attached to a table/column for data dictionaries."""

    target_concept: str = Field(min_length=1)
    canonical_term: str = Field(min_length=1)
    synonyms: tuple[str, ...] = ()


def compute_schema_hash_v2(dialect: Dialect, tables: tuple[QualifiedTable, ...]) -> str:
    """Compute ``H(sorted(qualified objects, types, keys, constraints))`` excluding ``captured_at``."""
    canonical_tables = []
    for tbl in sorted(tables, key=lambda t: t.qualified_name.lower()):
        canonical_tables.append(
            {
                "qualified_name": tbl.qualified_name.lower(),
                "columns": [
                    {
                        "name": c.name.lower(),
                        "data_type": c.data_type.lower(),
                        "nullable": c.nullable,
                        "is_primary_key": c.is_primary_key,
                    }
                    for c in sorted(tbl.columns, key=lambda col: col.name.lower())
                ],
                "unique_constraints": [
                    {
                        "constraint_name": u.constraint_name.lower(),
                        "columns": [col.lower() for col in u.columns],
                    }
                    for u in sorted(tbl.unique_constraints, key=lambda uc: uc.constraint_name.lower())
                ],
                "grouped_foreign_keys": [
                    {
                        "constraint_name": fk.constraint_name.lower(),
                        "columns": [col.lower() for col in fk.columns],
                        "ref_table": fk.ref_table.lower(),
                        "ref_columns": [col.lower() for col in fk.ref_columns],
                    }
                    for fk in sorted(tbl.grouped_foreign_keys, key=lambda f: f.constraint_name.lower())
                ],
            }
        )
    payload = {"dialect": dialect.value, "tables": canonical_tables}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


__all__ = [
    "ApprovedTermNote",
    "GroupedForeignKey",
    "QualifiedTable",
    "SchemaSnapshotV2",
    "ScopedSchemaRef",
    "UniqueConstraintSpec",
    "compute_schema_hash_v2",
]
