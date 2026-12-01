"""Cost-weighted Steiner-like schema graph ranking over ScopedSchemaRef (V2/F1.05)."""

from __future__ import annotations

import heapq
from collections.abc import Sequence

from pydantic import Field

from backend.core import Contract, ScopedSchemaRef
from backend.schema_intelligence import RelationCardinality, analyze_cardinality


class RankedJoinEdge(Contract):
    """Single directed edge in a ranked join path with explicit cost breakdown."""

    constraint_name: str
    from_table: str
    from_columns: tuple[str, ...]
    to_table: str
    to_columns: tuple[str, ...]
    cardinality: RelationCardinality
    cost: float = Field(gt=0.0)


class RankedSchemaGraph(Contract):
    """Deterministic multi-table subgraph connecting terminals within RBAC scope."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    terminals: tuple[str, ...]
    bridge_tables: tuple[str, ...] = ()
    included_tables: tuple[str, ...] = ()
    edges: tuple[RankedJoinEdge, ...] = ()
    total_cost: float = Field(ge=0.0)
    connected: bool
    needs_clarification: bool
    clarification_reason: str | None = None


class SchemaGraphRanker:
    """Connects requested terminals across ``ScopedSchemaRef`` via weighted shortest paths."""

    def __init__(self, *, unknown_penalty: float = 1.5, fanout_penalty: float = 0.8) -> None:
        if unknown_penalty < 0 or fanout_penalty < 0:
            raise ValueError("Ceza katsayıları negatif olamaz.")
        self._lam = unknown_penalty
        self._mu = fanout_penalty

    def _canonical_table(self, name: str, scoped: ScopedSchemaRef) -> str | None:
        key = name.strip().lower()
        for tbl in scoped.tables:
            if tbl.qualified_name.lower() == key or tbl.table_name.lower() == key:
                return tbl.qualified_name
        return None

    def _build_adj(self, scoped: ScopedSchemaRef) -> dict[str, list[RankedJoinEdge]]:
        adj: dict[str, list[RankedJoinEdge]] = {tbl.qualified_name: [] for tbl in scoped.tables}
        evidences = analyze_cardinality(scoped)
        for ev in evidences:
            if ev.from_table not in adj or ev.to_table not in adj:
                continue
            unknown = 1.0 if ev.cardinality is RelationCardinality.UNKNOWN else 0.0
            fwd_fanout = 0.2 if ev.cardinality is RelationCardinality.MANY_TO_ONE else 0.0
            rev_fanout = 1.0 if ev.cardinality is RelationCardinality.MANY_TO_ONE else 0.0

            fwd_cost = round(1.0 + self._lam * unknown + self._mu * fwd_fanout, 6)
            rev_cost = round(1.0 + self._lam * unknown + self._mu * rev_fanout, 6)
            adj[ev.from_table].append(
                RankedJoinEdge(
                    constraint_name=ev.constraint_name,
                    from_table=ev.from_table,
                    from_columns=ev.from_columns,
                    to_table=ev.to_table,
                    to_columns=ev.to_columns,
                    cardinality=ev.cardinality,
                    cost=fwd_cost,
                )
            )
            adj[ev.to_table].append(
                RankedJoinEdge(
                    constraint_name=ev.constraint_name,
                    from_table=ev.to_table,
                    from_columns=ev.to_columns,
                    to_table=ev.from_table,
                    to_columns=ev.from_columns,
                    cardinality=ev.cardinality,
                    cost=rev_cost,
                )
            )
        for edges in adj.values():
            edges.sort(key=lambda e: (e.cost, e.to_table.lower(), e.constraint_name.lower()))
        return adj

    def _shortest_path(
        self,
        adj: dict[str, list[RankedJoinEdge]],
        src: str,
        dst: str,
    ) -> tuple[float, tuple[RankedJoinEdge, ...]] | None:
        if src == dst:
            return 0.0, ()
        best: dict[str, tuple[float, tuple[str, ...]]] = {src: (0.0, (src.lower(),))}
        parent_edge: dict[str, RankedJoinEdge] = {}
        heap: list[tuple[float, tuple[str, ...], str]] = [(0.0, (src.lower(),), src)]

        while heap:
            cost, tie_nodes, node = heapq.heappop(heap)
            if (cost, tie_nodes) != best.get(node):
                continue
            if node == dst:
                path: list[RankedJoinEdge] = []
                cur = dst
                while cur != src:
                    edge = parent_edge[cur]
                    path.append(edge)
                    cur = edge.from_table
                path.reverse()
                return cost, tuple(path)
            for edge in adj.get(node, ()):
                cand = (round(cost + edge.cost, 6), (*tie_nodes, edge.to_table.lower()))
                prev = best.get(edge.to_table)
                if prev is None or cand < prev:
                    best[edge.to_table] = cand
                    parent_edge[edge.to_table] = edge
                    heapq.heappush(heap, (cand[0], cand[1], edge.to_table))
        return None

    def rank(self, terminals: Sequence[str], scoped: ScopedSchemaRef) -> RankedSchemaGraph:
        """Compute approximate Steiner tree connecting ``terminals`` over ``scoped`` only."""
        resolved: list[str] = []
        missing: list[str] = []
        for raw in terminals:
            canon = self._canonical_table(raw, scoped)
            if canon is None:
                missing.append(raw)
            elif canon not in resolved:
                resolved.append(canon)

        if missing:
            return RankedSchemaGraph(
                scope_hash=scoped.scope_hash,
                terminals=tuple(terminals),
                total_cost=0.0,
                connected=False,
                needs_clarification=True,
                clarification_reason=(
                    f"İstenen tablolar yetki kapsamı dışında veya eksik: {', '.join(sorted(missing))}"
                ),
            )

        if len(resolved) <= 1:
            return RankedSchemaGraph(
                scope_hash=scoped.scope_hash,
                terminals=tuple(resolved),
                included_tables=tuple(resolved),
                total_cost=0.0,
                connected=True,
                needs_clarification=False,
            )

        adj = self._build_adj(scoped)
        selected_terminals: set[str] = {resolved[0]}
        remaining: set[str] = set(resolved[1:])
        chosen_edges: list[RankedJoinEdge] = []
        seen_edge_keys: set[tuple[str, str, str]] = set()
        total_cost = 0.0

        while remaining:
            best_choice: tuple[float, str, str, tuple[RankedJoinEdge, ...]] | None = None
            for src in sorted(selected_terminals):
                for dst in sorted(remaining):
                    res = self._shortest_path(adj, src, dst)
                    if res is None:
                        continue
                    pcost, pedges = res
                    if best_choice is None or (pcost, dst.lower(), src.lower()) < (
                        best_choice[0],
                        best_choice[2].lower(),
                        best_choice[1].lower(),
                    ):
                        best_choice = (pcost, src, dst, pedges)
            if best_choice is None:
                return RankedSchemaGraph(
                    scope_hash=scoped.scope_hash,
                    terminals=tuple(resolved),
                    included_tables=tuple(sorted(selected_terminals)),
                    total_cost=round(total_cost, 6),
                    connected=False,
                    needs_clarification=True,
                    clarification_reason=(
                        "Kapsamlı şema içinde birleştirme yolu bulunamadı (kopuk bileşenler)."
                    ),
                )
            pcost, _src, dst, pedges = best_choice
            selected_terminals.add(dst)
            remaining.remove(dst)
            for edge in pedges:
                pair_key = tuple(sorted((edge.from_table.lower(), edge.to_table.lower())))
                ekey = (edge.constraint_name.lower(), pair_key[0], pair_key[1])
                if ekey not in seen_edge_keys:
                    seen_edge_keys.add(ekey)
                    chosen_edges.append(edge)
                    total_cost += edge.cost

        included: set[str] = set(resolved)
        for edge in chosen_edges:
            included.add(edge.from_table)
            included.add(edge.to_table)
        bridges = tuple(sorted(included - set(resolved)))

        return RankedSchemaGraph(
            scope_hash=scoped.scope_hash,
            terminals=tuple(resolved),
            bridge_tables=bridges,
            included_tables=tuple(sorted(included)),
            edges=tuple(chosen_edges),
            total_cost=round(total_cost, 6),
            connected=True,
            needs_clarification=False,
        )


__all__ = [
    "RankedJoinEdge",
    "RankedSchemaGraph",
    "SchemaGraphRanker",
]
