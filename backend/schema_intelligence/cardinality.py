"""Evidence-based FK cardinality analysis with composite-key support (V2/F1.04)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from backend.core import Contract, QualifiedTable, SchemaSnapshotV2, ScopedSchemaRef


class RelationCardinality(StrEnum):
    """Supported foreign-key cardinality classifications."""

    ONE_TO_ONE = "1:1"
    MANY_TO_ONE = "N:1"
    ONE_TO_MANY = "1:N"
    UNKNOWN = "unknown"


class RelationDirection(StrEnum):
    """Direction of join traversal relative to FK -> PK."""

    FORWARD = "fk_to_pk"
    REVERSE = "pk_to_fk"


class RelationEvidence(Contract):
    """Cardinality evidence grounded strictly in PK, unique, and NOT NULL constraints."""

    constraint_name: str = Field(min_length=1)
    from_table: str = Field(min_length=1)
    from_columns: tuple[str, ...] = Field(min_length=1)
    to_table: str = Field(min_length=1)
    to_columns: tuple[str, ...] = Field(min_length=1)
    cardinality: RelationCardinality
    direction: RelationDirection = RelationDirection.FORWARD
    evidence_reason: str


def _resolve_table(
    name: str,
    by_qualified: dict[str, QualifiedTable],
    by_base: dict[str, list[QualifiedTable]],
) -> QualifiedTable | None:
    key = name.strip().lower()
    if key in by_qualified:
        return by_qualified[key]
    matches = by_base.get(key, [])
    return matches[0] if len(matches) == 1 else None


def _is_unique_key(table: QualifiedTable, cols: tuple[str, ...], *, require_not_null: bool) -> bool:
    target_set = frozenset(c.lower() for c in cols)
    if not target_set:
        return False

    col_map = {c.name.lower(): c for c in table.columns}
    if any(name not in col_map for name in target_set):
        return False
    if require_not_null and any(col_map[name].nullable for name in target_set):
        return False

    pk_cols = frozenset(c.name.lower() for c in table.columns if c.is_primary_key)
    if pk_cols and target_set == pk_cols:
        return True

    return any(frozenset(c.lower() for c in uc.columns) == target_set for uc in table.unique_constraints)


def analyze_cardinality(schema: SchemaSnapshotV2 | ScopedSchemaRef) -> tuple[RelationEvidence, ...]:
    """Classify each grouped FK relation using explicit PK/unique/NOT-NULL evidence only."""
    by_qualified: dict[str, QualifiedTable] = {}
    by_base: dict[str, list[QualifiedTable]] = {}
    for tbl in schema.tables:
        by_qualified[tbl.qualified_name.lower()] = tbl
        by_base.setdefault(tbl.table_name.lower(), []).append(tbl)

    results: list[RelationEvidence] = []
    for tbl in sorted(schema.tables, key=lambda t: t.qualified_name.lower()):
        for fk in sorted(tbl.grouped_foreign_keys, key=lambda f: f.constraint_name.lower()):
            ref_tbl = _resolve_table(fk.ref_table, by_qualified, by_base)
            if ref_tbl is None:
                results.append(
                    RelationEvidence(
                        constraint_name=fk.constraint_name,
                        from_table=tbl.qualified_name,
                        from_columns=fk.columns,
                        to_table=fk.ref_table,
                        to_columns=fk.ref_columns,
                        cardinality=RelationCardinality.UNKNOWN,
                        evidence_reason="Hedef tablo kapsam içinde bulunamadı.",
                    )
                )
                continue

            if len(fk.columns) != len(fk.ref_columns):
                results.append(
                    RelationEvidence(
                        constraint_name=fk.constraint_name,
                        from_table=tbl.qualified_name,
                        from_columns=fk.columns,
                        to_table=ref_tbl.qualified_name,
                        to_columns=fk.ref_columns,
                        cardinality=RelationCardinality.UNKNOWN,
                        evidence_reason="Kaynak ve hedef sütun sayıları eşleşmiyor.",
                    )
                )
                continue

            target_unique = _is_unique_key(ref_tbl, fk.ref_columns, require_not_null=False)
            source_unique_nn = _is_unique_key(tbl, fk.columns, require_not_null=True)

            if source_unique_nn and target_unique:
                cardinality = RelationCardinality.ONE_TO_ONE
                reason = "Hem kaynak (NOT NULL + tekil/PK) hem hedef anahtar tekil kanıta sahip."
            elif target_unique:
                cardinality = RelationCardinality.MANY_TO_ONE
                reason = "Hedef sütunlar PK veya tekil kısıtla eşleşiyor; kaynak tekil değil."
            else:
                cardinality = RelationCardinality.UNKNOWN
                reason = "Yabancı anahtar kısıtı için yeterli PK/tekil kanıtı yok."

            results.append(
                RelationEvidence(
                    constraint_name=fk.constraint_name,
                    from_table=tbl.qualified_name,
                    from_columns=fk.columns,
                    to_table=ref_tbl.qualified_name,
                    to_columns=fk.ref_columns,
                    cardinality=cardinality,
                    direction=RelationDirection.FORWARD,
                    evidence_reason=reason,
                )
            )
    return tuple(results)


__all__ = [
    "RelationCardinality",
    "RelationDirection",
    "RelationEvidence",
    "analyze_cardinality",
]
