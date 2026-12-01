"""Composite-safe, cardinality-checked JOIN planning blocking Cartesian/unknown fanout (V2/F2.05)."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import Contract, GroupedForeignKey, QualifiedTable, ScopedSchemaRef
from backend.query_planner.logical_plan import LogicalPlanTypeError


class PlannedJoin(Contract):
    """Single verified relational join edge with composite key closure."""

    constraint_name: str
    left_table: str
    right_table: str
    join_type: Literal["INNER", "LEFT"]
    on_left_columns: tuple[str, ...]
    on_right_columns: tuple[str, ...]
    cardinality: Literal["1:1", "N:1", "1:N", "unknown"]


class JoinSpec(Contract):
    """Ordered join plan grounded strictly in ``ScopedSchemaRef`` FK metadata."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_table: str
    joins: tuple[PlannedJoin, ...]
    joined_tables: tuple[str, ...]


def _resolve_tbl(name: str, scoped: ScopedSchemaRef) -> QualifiedTable | None:
    key = name.strip().lower()
    for tbl in scoped.tables:
        if tbl.qualified_name.lower() == key or tbl.table_name.lower() == key:
            return tbl
    return None


def _is_unique_or_pk(table: QualifiedTable, cols: tuple[str, ...]) -> bool:
    tset = {c.lower() for c in cols}
    pk = {c.name.lower() for c in table.columns if c.is_primary_key}
    if pk and tset == pk:
        return True
    return any({c.lower() for c in uc.columns} == tset for uc in table.unique_constraints)


def _edge_candidates(
    scoped: ScopedSchemaRef,
) -> dict[
    str,
    list[
        tuple[
            str, GroupedForeignKey, tuple[str, ...], tuple[str, ...], Literal["1:1", "N:1", "1:N", "unknown"]
        ]
    ],
]:
    adj: dict[
        str,
        list[
            tuple[
                str,
                GroupedForeignKey,
                tuple[str, ...],
                tuple[str, ...],
                Literal["1:1", "N:1", "1:N", "unknown"],
            ]
        ],
    ] = {t.qualified_name: [] for t in scoped.tables}
    by_q = {t.qualified_name.lower(): t for t in scoped.tables}
    by_b = {t.table_name.lower(): t for t in scoped.tables}

    for tbl in scoped.tables:
        for fk in tbl.grouped_foreign_keys:
            ref_tbl = by_q.get(fk.ref_table.lower()) or by_b.get(fk.ref_table.lower())
            if ref_tbl is None:
                continue
            target_unique = _is_unique_or_pk(ref_tbl, fk.ref_columns)
            src_unique = _is_unique_or_pk(tbl, fk.columns)
            src_not_null = all(
                not c.nullable for c in tbl.columns if c.name.lower() in {fc.lower() for fc in fk.columns}
            )
            if target_unique and src_unique and src_not_null:
                fwd_card: Literal["1:1", "N:1", "1:N", "unknown"] = "1:1"
                rev_card: Literal["1:1", "N:1", "1:N", "unknown"] = "1:1"
            elif target_unique:
                fwd_card = "N:1"
                rev_card = "1:N"
            else:
                fwd_card = "unknown"
                rev_card = "unknown"

            adj[tbl.qualified_name].append((ref_tbl.qualified_name, fk, fk.columns, fk.ref_columns, fwd_card))
            adj[ref_tbl.qualified_name].append((tbl.qualified_name, fk, fk.ref_columns, fk.columns, rev_card))
    return adj


def plan_joins(
    base_table: str,
    required_tables: Sequence[str],
    scoped: ScopedSchemaRef,
    *,
    optional_tables: Sequence[str] = (),
    allow_unknown_fanout: bool = False,
) -> JoinSpec:
    """Connect ``base_table`` to ``required_tables`` rejecting Cartesian or unsafe fanout plans."""
    base_tbl = _resolve_tbl(base_table, scoped)
    if base_tbl is None:
        raise LogicalPlanTypeError(f"Ana tablo yetki kapsamı dışında: {base_table}")

    opt_set = {t.strip().lower() for t in optional_tables}
    targets: list[str] = []
    for tname in required_tables:
        tbl = _resolve_tbl(tname, scoped)
        if tbl is None:
            raise LogicalPlanTypeError(f"İstenen JOIN tablosu yetki kapsamı dışında: {tname}")
        if tbl.qualified_name != base_tbl.qualified_name and tbl.qualified_name not in targets:
            targets.append(tbl.qualified_name)

    adj = _edge_candidates(scoped)
    joined: list[str] = [base_tbl.qualified_name]
    planned: list[PlannedJoin] = []

    for target in targets:
        if target in joined:
            continue
        # Shortest FK path from any already joined table
        queue: deque[tuple[str, list[PlannedJoin]]] = deque((j, []) for j in joined)
        visited: set[str] = set(joined)
        found_path: list[PlannedJoin] | None = None

        while queue:
            cur, path = queue.popleft()
            if cur == target:
                found_path = path
                break
            for nxt, fk, lcols, rcols, card in adj.get(cur, ()):
                if nxt in visited:
                    continue
                if card in {"unknown", "1:N"} and not allow_unknown_fanout:
                    continue
                visited.add(nxt)
                nxt_short = nxt.rsplit(".", 1)[-1].lower()
                is_opt = nxt.lower() in opt_set or nxt_short in opt_set
                cur_tbl = _resolve_tbl(cur, scoped)
                src_nullable = any(
                    c.nullable
                    for c in (cur_tbl.columns if cur_tbl is not None else ())
                    if c.name.lower() in {lc.lower() for lc in lcols}
                )
                jtype: Literal["INNER", "LEFT"] = "LEFT" if (is_opt or src_nullable) else "INNER"
                step = PlannedJoin(
                    constraint_name=fk.constraint_name,
                    left_table=cur,
                    right_table=nxt,
                    join_type=jtype,
                    on_left_columns=lcols,
                    on_right_columns=rcols,
                    cardinality=card,
                )
                queue.append((nxt, [*path, step]))

        if found_path is None:
            raise LogicalPlanTypeError(
                f"Güvenli FK yolu bulunamadı; Kartezyen veya kontrolsüz fanout join reddedildi: "
                f"{base_tbl.qualified_name} -> {target}"
            )
        for step in found_path:
            if step.right_table not in joined:
                joined.append(step.right_table)
                planned.append(step)

    return JoinSpec(
        scope_hash=scoped.scope_hash,
        base_table=base_tbl.qualified_name,
        joins=tuple(planned),
        joined_tables=tuple(joined),
    )


__all__ = [
    "JoinSpec",
    "PlannedJoin",
    "plan_joins",
]
