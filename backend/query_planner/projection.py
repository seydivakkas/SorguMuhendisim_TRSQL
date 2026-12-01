"""Query-scoped projection planning excluding unrequested and denied columns (V2/F2.04)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core import Contract, ScopedSchemaRef, SortSpec
from backend.query_planner.logical_plan import LogicalPlanTypeError


class ProjectionColumn(Contract):
    """Single authorized output column selected in projection planning."""

    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    alias: str | None = None
    reason: str = "requested"


class ProjectionSpec(Contract):
    """Deterministic authorized projection and ordering specification."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    columns: tuple[ProjectionColumn, ...] = Field(min_length=1)
    order_by: tuple[SortSpec, ...] = ()
    include_primary_key: bool = False


def plan_projections(
    requested_columns: Sequence[tuple[str, str]],
    scoped: ScopedSchemaRef,
    *,
    order_by: Sequence[SortSpec] = (),
    include_pk_policy: bool = False,
) -> ProjectionSpec:
    """Resolve strictly ``requested_columns`` inside ``scoped``; PK added only under explicit policy."""
    if not requested_columns:
        raise LogicalPlanTypeError("Projeksiyon için en az bir sütun istenmelidir.")

    tbl_map = {}
    for tbl in scoped.tables:
        tbl_map[tbl.qualified_name.lower()] = tbl
        tbl_map.setdefault(tbl.table_name.lower(), tbl)

    chosen: list[ProjectionColumn] = []
    seen_keys: set[tuple[str, str]] = set()
    referenced_tables: list[str] = []

    for tbl_name, col_name in requested_columns:
        matched_tbl = tbl_map.get(tbl_name.strip().lower())
        if matched_tbl is None:
            raise LogicalPlanTypeError(f"İstenen tablo yetki kapsamı dışında: {tbl_name}")
        col = next((c for c in matched_tbl.columns if c.name.lower() == col_name.strip().lower()), None)
        if col is None:
            raise LogicalPlanTypeError(
                f"İstenen sütun yetki kapsamı dışında veya yok: {matched_tbl.qualified_name}.{col_name}"
            )
        if matched_tbl.qualified_name not in referenced_tables:
            referenced_tables.append(matched_tbl.qualified_name)
        key = (matched_tbl.qualified_name.lower(), col.name.lower())
        if key not in seen_keys:
            seen_keys.add(key)
            chosen.append(
                ProjectionColumn(
                    qualified_table=matched_tbl.qualified_name,
                    column_name=col.name,
                    data_type=col.data_type,
                    reason="requested",
                )
            )

    if include_pk_policy:
        for qname in referenced_tables:
            tbl = tbl_map[qname.lower()]
            for col in tbl.columns:
                if col.is_primary_key:
                    key = (tbl.qualified_name.lower(), col.name.lower())
                    if key not in seen_keys:
                        seen_keys.add(key)
                        chosen.append(
                            ProjectionColumn(
                                qualified_table=tbl.qualified_name,
                                column_name=col.name,
                                data_type=col.data_type,
                                reason="pk_policy",
                            )
                        )

    return ProjectionSpec(
        scope_hash=scoped.scope_hash,
        columns=tuple(chosen),
        order_by=tuple(order_by),
        include_primary_key=include_pk_policy,
    )


__all__ = [
    "ProjectionColumn",
    "ProjectionSpec",
    "plan_projections",
]
