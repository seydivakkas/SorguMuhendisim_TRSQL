"""RBAC-scoped Schema Explorer and ER Schema Graph services (Feature #4)."""

from __future__ import annotations

from backend.core import (
    AuthContext,
    SchemaExplorerEntryDTO,
    SchemaGraphColumnDTO,
    SchemaGraphEdgeDTO,
    SchemaGraphNodeDTO,
    SchemaGraphViewDTO,
    SchemaViewDTO,
)
from backend.orchestration.studio_connections import StudioConnectionService
from backend.schema_intelligence import analyze_cardinality, build_data_dictionary
from backend.turkish_nlp import tr_casefold


class StudioSchemaService:
    """Builds RBAC-filtered Schema Explorer and ER Graph payloads before HTTP serialization."""

    def __init__(self, connections: StudioConnectionService) -> None:
        self._connections = connections

    def get_schema_view(
        self,
        auth: AuthContext,
        connection_id: str,
        *,
        q: str | None = None,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[SchemaViewDTO, str]:
        """Return ``(SchemaViewDTO, etag)`` containing strictly authorized tables/columns."""
        desc, _, _, scoped = self._connections.resolve_scoped_schema(auth, connection_id)
        dictionary = build_data_dictionary(scoped, include_samples=False)

        desc_lookup: dict[tuple[str, str], str] = {}
        for tbl in scoped.tables:
            for col in tbl.columns:
                desc_lookup[(tbl.qualified_name.lower(), col.name.lower())] = col.description or ""

        entries: list[SchemaExplorerEntryDTO] = []
        needle = tr_casefold(q.strip()) if q and q.strip() else ""
        for item in dictionary.entries:
            col_desc = desc_lookup.get(
                (item.qualified_table.lower(), item.column_name.lower()),
                "",
            )
            if needle:
                haystack = " ".join(
                    (
                        item.qualified_table,
                        item.column_name,
                        item.data_type,
                        " ".join(item.canonical_terms),
                        col_desc,
                    )
                )
                if needle not in tr_casefold(haystack):
                    continue
            entries.append(
                SchemaExplorerEntryDTO(
                    qualified_table=item.qualified_table,
                    column_name=item.column_name,
                    data_type=item.data_type,
                    nullable=item.nullable,
                    is_primary_key=item.is_primary_key,
                    canonical_terms=item.canonical_terms,
                    description=col_desc,
                )
            )

        total_entries = len(entries)
        paged = tuple(entries[offset : offset + limit])
        etag = f'"{scoped.scope_hash}:r{desc.revision}"'
        view = SchemaViewDTO(
            connection_id=connection_id,
            schema_hash=scoped.schema_hash,
            scope_hash=scoped.scope_hash,
            snapshot_revision=f"r{desc.revision}:{scoped.schema_hash[:12]}",
            entries=paged,
            total_entries=total_entries,
        )
        return view, etag

    def get_schema_graph(
        self,
        auth: AuthContext,
        connection_id: str,
    ) -> tuple[SchemaGraphViewDTO, str]:
        """Return ``(SchemaGraphViewDTO, etag)`` omitting all denied tables/columns/FKs."""
        desc, _, _, scoped = self._connections.resolve_scoped_schema(auth, connection_id)
        evidences = analyze_cardinality(scoped)

        nodes = tuple(
            SchemaGraphNodeDTO(
                qualified_name=tbl.qualified_name,
                table_name=tbl.table_name,
                schema_name=tbl.schema_name,
                columns=tuple(
                    SchemaGraphColumnDTO(
                        name=col.name,
                        data_type=col.data_type,
                        is_primary_key=col.is_primary_key,
                    )
                    for col in tbl.columns
                ),
            )
            for tbl in sorted(scoped.tables, key=lambda t: t.qualified_name.lower())
        )
        edges = tuple(
            SchemaGraphEdgeDTO(
                constraint_name=ev.constraint_name,
                from_table=ev.from_table,
                from_columns=ev.from_columns,
                to_table=ev.to_table,
                to_columns=ev.to_columns,
                cardinality=ev.cardinality,
            )
            for ev in evidences
        )
        etag = f'"{scoped.scope_hash}:r{desc.revision}"'
        view = SchemaGraphViewDTO(
            connection_id=connection_id,
            scope_hash=scoped.scope_hash,
            nodes=nodes,
            edges=edges,
        )
        return view, etag


__all__ = ["StudioSchemaService"]
