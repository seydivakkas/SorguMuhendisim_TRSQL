"""RBAC-scoped live data dictionary builder excluding raw samples by default (V2/F6.08)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import Field

from backend.core import ApprovedTermNote, Contract, ScopedSchemaRef


class DataDictionaryEntry(Contract):
    """Single authorized column entry enriched with approved glossary terms."""

    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    nullable: bool
    is_primary_key: bool
    canonical_terms: tuple[str, ...] = ()
    synonyms: tuple[str, ...] = ()
    sample_values: tuple[str, ...] = ()


class DataDictionary(Contract):
    """RBAC-scoped data dictionary for prompts, schema UI, and term enrichment."""

    connection_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    includes_samples: bool = False
    entries: tuple[DataDictionaryEntry, ...] = ()


def _match_notes(
    qualified_table: str,
    table_name: str,
    column_name: str,
    notes_by_target: Mapping[str, list[ApprovedTermNote]],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    keys = (
        f"{qualified_table.lower()}.{column_name.lower()}",
        f"{table_name.lower()}.{column_name.lower()}",
        column_name.lower(),
    )
    terms: list[str] = []
    synonyms: list[str] = []
    for key in keys:
        for note in notes_by_target.get(key, ()):
            if note.canonical_term not in terms:
                terms.append(note.canonical_term)
            for syn in note.synonyms:
                if syn not in synonyms:
                    synonyms.append(syn)
    return tuple(terms), tuple(synonyms)


def build_data_dictionary(
    scoped: ScopedSchemaRef,
    *,
    glossary_notes: Sequence[ApprovedTermNote] = (),
    include_samples: bool = False,
    sample_lookup: Mapping[str, Sequence[str]] | None = None,
) -> DataDictionary:
    """Build a dictionary solely from ``scoped``; raw samples are omitted unless explicitly enabled."""
    notes_by_target: dict[str, list[ApprovedTermNote]] = {}
    for note in glossary_notes:
        notes_by_target.setdefault(note.target_concept.strip().lower(), []).append(note)

    entries: list[DataDictionaryEntry] = []
    for tbl in sorted(scoped.tables, key=lambda t: t.qualified_name.lower()):
        for col in sorted(tbl.columns, key=lambda c: c.name.lower()):
            terms, synonyms = _match_notes(tbl.qualified_name, tbl.table_name, col.name, notes_by_target)
            samples: tuple[str, ...] = ()
            if include_samples and sample_lookup is not None:
                qkey = f"{tbl.qualified_name.lower()}.{col.name.lower()}"
                bkey = f"{tbl.table_name.lower()}.{col.name.lower()}"
                raw_samples = sample_lookup.get(qkey) or sample_lookup.get(bkey) or ()
                samples = tuple(str(v) for v in raw_samples)
            entries.append(
                DataDictionaryEntry(
                    qualified_table=tbl.qualified_name,
                    column_name=col.name,
                    data_type=col.data_type,
                    nullable=col.nullable,
                    is_primary_key=col.is_primary_key,
                    canonical_terms=terms,
                    synonyms=synonyms,
                    sample_values=samples,
                )
            )

    return DataDictionary(
        connection_id=scoped.connection_id,
        tenant_id=scoped.tenant_id,
        schema_hash=scoped.schema_hash,
        policy_hash=scoped.policy_hash,
        scope_hash=scoped.scope_hash,
        includes_samples=include_samples,
        entries=tuple(entries),
    )


__all__ = [
    "DataDictionary",
    "DataDictionaryEntry",
    "build_data_dictionary",
]
