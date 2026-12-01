"""Canonical schema diff between two snapshots or scoped projections (V2/F6.07)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.core import (
    ColumnInfo,
    Contract,
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    ScopedSchemaRef,
    UniqueConstraintSpec,
)


class ColumnChange(Contract):
    """Single column-level difference between two schema snapshots."""

    table_name: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    change_type: Literal[
        "added",
        "removed",
        "type_changed",
        "nullability_changed",
        "pk_changed",
    ]
    detail: str
    breaking: bool


class ConstraintChange(Contract):
    """Unique or foreign-key constraint difference between two schema snapshots."""

    table_name: str = Field(min_length=1)
    constraint_name: str = Field(min_length=1)
    kind: Literal["unique", "foreign_key"]
    change_type: Literal["added", "removed", "modified"]
    detail: str
    breaking: bool


class SchemaDiff(Contract):
    """Deterministic structural diff between two schema versions."""

    previous_schema_hash: str
    current_schema_hash: str
    added_tables: tuple[str, ...] = ()
    removed_tables: tuple[str, ...] = ()
    column_changes: tuple[ColumnChange, ...] = ()
    constraint_changes: tuple[ConstraintChange, ...] = ()
    breaking: bool = False
    has_changes: bool = False


def _fk_signature(fk: GroupedForeignKey) -> tuple[str, str, str, str]:
    return (
        fk.constraint_name.lower(),
        ",".join(c.lower() for c in fk.columns),
        fk.ref_table.lower(),
        ",".join(c.lower() for c in fk.ref_columns),
    )


def _uc_signature(uc: UniqueConstraintSpec) -> tuple[str, str]:
    return (
        uc.constraint_name.lower(),
        ",".join(c.lower() for c in uc.columns),
    )


def _diff_columns(
    table_key: str,
    prev_cols: dict[str, ColumnInfo],
    curr_cols: dict[str, ColumnInfo],
) -> list[ColumnChange]:
    changes: list[ColumnChange] = []
    for cname in sorted(set(prev_cols) - set(curr_cols)):
        changes.append(
            ColumnChange(
                table_name=table_key,
                column_name=prev_cols[cname].name,
                change_type="removed",
                detail=f"Sütun kaldırıldı: {prev_cols[cname].name}",
                breaking=True,
            )
        )
    for cname in sorted(set(curr_cols) - set(prev_cols)):
        changes.append(
            ColumnChange(
                table_name=table_key,
                column_name=curr_cols[cname].name,
                change_type="added",
                detail=f"Yeni sütun eklendi: {curr_cols[cname].name}",
                breaking=False,
            )
        )
    for cname in sorted(set(prev_cols) & set(curr_cols)):
        p = prev_cols[cname]
        c = curr_cols[cname]
        if p.data_type.lower() != c.data_type.lower():
            changes.append(
                ColumnChange(
                    table_name=table_key,
                    column_name=c.name,
                    change_type="type_changed",
                    detail=f"Tür değişti: {p.data_type} -> {c.data_type}",
                    breaking=True,
                )
            )
        if p.nullable != c.nullable:
            changes.append(
                ColumnChange(
                    table_name=table_key,
                    column_name=c.name,
                    change_type="nullability_changed",
                    detail=f"NULL kuralı değişti: {p.nullable} -> {c.nullable}",
                    breaking=True,
                )
            )
        if p.is_primary_key != c.is_primary_key:
            changes.append(
                ColumnChange(
                    table_name=table_key,
                    column_name=c.name,
                    change_type="pk_changed",
                    detail=f"Birincil anahtar değişti: {p.is_primary_key} -> {c.is_primary_key}",
                    breaking=True,
                )
            )
    return changes


def _diff_constraints(
    table_key: str,
    prev_tbl: QualifiedTable,
    curr_tbl: QualifiedTable,
) -> list[ConstraintChange]:
    changes: list[ConstraintChange] = []
    prev_ucs = {uc.constraint_name.lower(): uc for uc in prev_tbl.unique_constraints}
    curr_ucs = {uc.constraint_name.lower(): uc for uc in curr_tbl.unique_constraints}

    for name in sorted(set(prev_ucs) - set(curr_ucs)):
        changes.append(
            ConstraintChange(
                table_name=table_key,
                constraint_name=prev_ucs[name].constraint_name,
                kind="unique",
                change_type="removed",
                detail="Tekillik kısıtı kaldırıldı.",
                breaking=True,
            )
        )
    for name in sorted(set(curr_ucs) - set(prev_ucs)):
        changes.append(
            ConstraintChange(
                table_name=table_key,
                constraint_name=curr_ucs[name].constraint_name,
                kind="unique",
                change_type="added",
                detail="Yeni tekillik kısıtı eklendi.",
                breaking=False,
            )
        )
    for name in sorted(set(prev_ucs) & set(curr_ucs)):
        if _uc_signature(prev_ucs[name]) != _uc_signature(curr_ucs[name]):
            changes.append(
                ConstraintChange(
                    table_name=table_key,
                    constraint_name=curr_ucs[name].constraint_name,
                    kind="unique",
                    change_type="modified",
                    detail="Tekillik kısıtı sütunları değişti.",
                    breaking=True,
                )
            )

    prev_fks = {fk.constraint_name.lower(): fk for fk in prev_tbl.grouped_foreign_keys}
    curr_fks = {fk.constraint_name.lower(): fk for fk in curr_tbl.grouped_foreign_keys}

    for name in sorted(set(prev_fks) - set(curr_fks)):
        changes.append(
            ConstraintChange(
                table_name=table_key,
                constraint_name=prev_fks[name].constraint_name,
                kind="foreign_key",
                change_type="removed",
                detail="Yabancı anahtar kısıtı kaldırıldı.",
                breaking=True,
            )
        )
    for name in sorted(set(curr_fks) - set(prev_fks)):
        changes.append(
            ConstraintChange(
                table_name=table_key,
                constraint_name=curr_fks[name].constraint_name,
                kind="foreign_key",
                change_type="added",
                detail="Yeni yabancı anahtar kısıtı eklendi.",
                breaking=False,
            )
        )
    for name in sorted(set(prev_fks) & set(curr_fks)):
        if _fk_signature(prev_fks[name]) != _fk_signature(curr_fks[name]):
            changes.append(
                ConstraintChange(
                    table_name=table_key,
                    constraint_name=curr_fks[name].constraint_name,
                    kind="foreign_key",
                    change_type="modified",
                    detail="Yabancı anahtar kısıtı tanımı değişti.",
                    breaking=True,
                )
            )
    return changes


def diff_snapshots(
    previous: SchemaSnapshotV2 | ScopedSchemaRef,
    current: SchemaSnapshotV2 | ScopedSchemaRef,
) -> SchemaDiff:
    """Compare two schemas canonically; order-only permutations produce an empty diff."""
    prev_tables = {t.qualified_name.lower(): t for t in previous.tables}
    curr_tables = {t.qualified_name.lower(): t for t in current.tables}

    removed = tuple(prev_tables[k].qualified_name for k in sorted(set(prev_tables) - set(curr_tables)))
    added = tuple(curr_tables[k].qualified_name for k in sorted(set(curr_tables) - set(prev_tables)))

    col_changes: list[ColumnChange] = []
    con_changes: list[ConstraintChange] = []
    for tkey in sorted(set(prev_tables) & set(curr_tables)):
        p_tbl = prev_tables[tkey]
        c_tbl = curr_tables[tkey]
        p_cols = {c.name.lower(): c for c in p_tbl.columns}
        c_cols = {c.name.lower(): c for c in c_tbl.columns}
        col_changes.extend(_diff_columns(c_tbl.qualified_name, p_cols, c_cols))
        con_changes.extend(_diff_constraints(c_tbl.qualified_name, p_tbl, c_tbl))

    breaking = (
        bool(removed) or any(ch.breaking for ch in col_changes) or any(ch.breaking for ch in con_changes)
    )
    has_changes = bool(added or removed or col_changes or con_changes)

    return SchemaDiff(
        previous_schema_hash=previous.schema_hash,
        current_schema_hash=current.schema_hash,
        added_tables=added,
        removed_tables=removed,
        column_changes=tuple(col_changes),
        constraint_changes=tuple(con_changes),
        breaking=breaking,
        has_changes=has_changes,
    )


__all__ = [
    "ColumnChange",
    "ConstraintChange",
    "SchemaDiff",
    "diff_snapshots",
]
