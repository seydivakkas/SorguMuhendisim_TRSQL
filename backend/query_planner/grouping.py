"""GROUP BY / HAVING planner separating row filters from post-aggregate predicates (V2/F2.08)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import ColumnRef, Contract, FilterPredicate, ScopedSchemaRef
from backend.query_planner.logical_plan import LogicalPlanTypeError

HavingOp = Literal["=", "!=", "<", "<=", ">", ">="]


class HavingPredicate(Contract):
    """Typed post-aggregate HAVING condition operating strictly on an aggregate metric."""

    agg_func: Literal["COUNT", "SUM", "AVG", "MIN", "MAX"]
    column: ColumnRef | None = None
    op: HavingOp
    threshold: int | float


class GroupingSpec(Contract):
    """Validated separation between row-level WHERE filters, GROUP BY keys, and HAVING clauses."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    group_by: tuple[ColumnRef, ...]
    fd_dependent_columns: tuple[str, ...] = ()
    where_predicates: tuple[FilterPredicate, ...] = ()
    having_predicates: tuple[HavingPredicate, ...] = ()


def plan_grouping_and_having(
    *,
    group_by: Sequence[ColumnRef],
    row_filters: Sequence[FilterPredicate] = (),
    having_filters: Sequence[HavingPredicate] = (),
    row_filter_marked_for_having: Sequence[FilterPredicate] = (),
    scoped: ScopedSchemaRef,
) -> GroupingSpec:
    """Plan GROUP BY keys + FD dependents while rejecting raw row filters placed into HAVING."""
    if row_filter_marked_for_having:
        raise LogicalPlanTypeError("Satır düzeyi (WHERE) filtreleri yanlışlıkla HAVING bloğuna taşınamaz.")

    valid_cols: dict[str, set[str]] = {}
    pk_tables: dict[str, set[str]] = {}
    for tbl in scoped.tables:
        q = tbl.qualified_name.lower()
        b = tbl.table_name.lower()
        cset = {c.name.lower() for c in tbl.columns}
        pks = {c.name.lower() for c in tbl.columns if c.is_primary_key}
        valid_cols[q] = cset
        valid_cols.setdefault(b, set()).update(cset)
        pk_tables[q] = pks
        pk_tables.setdefault(b, set()).update(pks)

    all_col_names = {cname for cols in valid_cols.values() for cname in cols}

    fd_dependents: list[str] = []
    for ref in group_by:
        cname = ref.column.lower()
        if ref.table:
            tkey = ref.table.lower()
            if cname not in valid_cols.get(tkey, set()):
                raise LogicalPlanTypeError(f"GROUP BY sütunu kapsamda yok: {ref.table}.{ref.column}")
            if cname in pk_tables.get(tkey, set()):
                for tbl in scoped.tables:
                    if tbl.qualified_name.lower() == tkey or tbl.table_name.lower() == tkey:
                        for col in tbl.columns:
                            if not col.is_primary_key:
                                fd_dependents.append(f"{tbl.qualified_name}.{col.name}")
        elif cname not in all_col_names:
            raise LogicalPlanTypeError(f"GROUP BY sütunu kapsamda yok: {ref.column}")

    for hp in having_filters:
        if hp.column is not None:
            hname = hp.column.column.lower()
            if hp.column.table:
                if hname not in valid_cols.get(hp.column.table.lower(), set()):
                    raise LogicalPlanTypeError(
                        f"HAVING sütunu kapsamda yok: {hp.column.table}.{hp.column.column}"
                    )
            elif hname not in all_col_names:
                raise LogicalPlanTypeError(f"HAVING sütunu kapsamda yok: {hp.column.column}")

    return GroupingSpec(
        scope_hash=scoped.scope_hash,
        group_by=tuple(group_by),
        fd_dependent_columns=tuple(dict.fromkeys(fd_dependents)),
        where_predicates=tuple(row_filters),
        having_predicates=tuple(having_filters),
    )


__all__ = [
    "GroupingSpec",
    "HavingOp",
    "HavingPredicate",
    "plan_grouping_and_having",
]
