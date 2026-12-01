"""Scope-checked read-only CTE and correlated subquery planner (V2/F2.09)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import ColumnRef, Contract, ScopedSchemaRef
from backend.query_planner.logical_plan import LogicalPlanTypeError, LogicalPlanV2


class CtePlanSpec(Contract):
    """Single read-only non-recursive CTE specification."""

    alias: str = Field(min_length=1)
    plan: LogicalPlanV2
    recursive: bool = False
    is_write_dml: bool = False


class SubqueryPredicateSpec(Contract):
    """Subquery correlation descriptor binding outer columns explicitly."""

    kind: Literal["EXISTS", "NOT_EXISTS", "IN", "SCALAR"]
    outer_tables: tuple[str, ...]
    inner_tables: tuple[str, ...]
    correlated_outer_refs: tuple[ColumnRef, ...] = ()


class SubquerySpec(Contract):
    """Validated CTE and correlated subquery bundle preserving read-only non-recursive bounds."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    ctes: tuple[CtePlanSpec, ...] = ()
    subqueries: tuple[SubqueryPredicateSpec, ...] = ()
    is_read_only: bool = True


def plan_subqueries_and_ctes(
    *,
    ctes: Sequence[CtePlanSpec] = (),
    subqueries: Sequence[SubqueryPredicateSpec] = (),
    scoped: ScopedSchemaRef,
) -> SubquerySpec:
    """Validate read-only non-recursive CTEs and unambiguous outer correlations."""
    scoped_cols: dict[str, set[str]] = {}
    for tbl in scoped.tables:
        cset = {c.name.lower() for c in tbl.columns}
        scoped_cols[tbl.qualified_name.lower()] = cset
        scoped_cols.setdefault(tbl.table_name.lower(), set()).update(cset)

    seen_cte_names: set[str] = set()
    for cte in ctes:
        if cte.is_write_dml:
            raise LogicalPlanTypeError(f"Yazma DML içeren CTE yasaktır: {cte.alias}")
        if cte.recursive:
            raise LogicalPlanTypeError(f"Özyinelemeli (RECURSIVE) CTE desteklenmiyor: {cte.alias}")
        if cte.plan.scope_hash != scoped.scope_hash:
            raise LogicalPlanTypeError(f"CTE kapsam özeti eşleşmiyor: {cte.alias}")
        key = cte.alias.lower()
        if key in seen_cte_names:
            raise LogicalPlanTypeError(f"Yinelenen CTE adı: {cte.alias}")
        seen_cte_names.add(key)

    for sq in subqueries:
        outer_lookup: dict[str, set[str]] = {}
        for ot in sq.outer_tables:
            okey = ot.lower()
            if okey not in scoped_cols:
                raise LogicalPlanTypeError(f"Dış tablo yetki kapsamı dışında: {ot}")
            outer_lookup[okey] = scoped_cols[okey]
            outer_lookup[okey.rsplit(".", 1)[-1]] = scoped_cols[okey]

        for ref in sq.correlated_outer_refs:
            cname = ref.column.lower()
            if ref.table:
                tkey = ref.table.lower()
                if cname not in outer_lookup.get(tkey, set()):
                    raise LogicalPlanTypeError(f"Korelasyonlu dış sütun bulunamadı: {ref.table}.{ref.column}")
            else:
                matches = [t for t, cols in outer_lookup.items() if cname in cols]
                if len(matches) != 1:
                    raise LogicalPlanTypeError(f"Belirsiz veya nitelemesiz korelasyon sütunu: {ref.column}")

    return SubquerySpec(
        scope_hash=scoped.scope_hash,
        ctes=tuple(ctes),
        subqueries=tuple(subqueries),
        is_read_only=True,
    )


__all__ = [
    "CtePlanSpec",
    "SubqueryPredicateSpec",
    "SubquerySpec",
    "plan_subqueries_and_ctes",
]
