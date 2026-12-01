"""Query-aware schema pruning within token budget preserving mandatory FK closure (V2/F1.06)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from pydantic import Field

from backend.core import Contract, QualifiedTable, ScopedSchemaRef
from backend.core.errors import ConfigError
from backend.schema_linking.budget import default_token_counter
from backend.schema_linking.graph_ranker import RankedJoinEdge, SchemaGraphRanker


class SchemaBudgetExceededError(ConfigError):
    """Raised when mandatory terminals and FK bridge closure exceed the prompt token budget."""


class PrunedTableEntry(Contract):
    """Pruned column projection for one included table."""

    qualified_table: str
    columns: tuple[str, ...]
    estimated_tokens: int = Field(ge=0)
    is_mandatory: bool


class PrunedSchema(Contract):
    """Budget-bounded scoped schema subset preserving join closure across terminals."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    included_tables: tuple[PrunedTableEntry, ...]
    pruned_tables: tuple[str, ...]
    mandatory_tables: tuple[str, ...]
    edges: tuple[RankedJoinEdge, ...]
    used_tokens: int = Field(ge=0)
    token_budget: int = Field(gt=0)


def _mandatory_columns(tbl: QualifiedTable, edges: Sequence[RankedJoinEdge]) -> set[str]:
    req: set[str] = {c.name for c in tbl.columns if c.is_primary_key}
    for edge in edges:
        if edge.from_table.lower() == tbl.qualified_name.lower():
            req.update(edge.from_columns)
        if edge.to_table.lower() == tbl.qualified_name.lower():
            req.update(edge.to_columns)
    return req


def _format_col(tbl: QualifiedTable, col_name: str) -> str:
    col = next(c for c in tbl.columns if c.name == col_name)
    pk = " PK" if col.is_primary_key else ""
    return f"{col.name} {col.data_type}{pk}"


def _estimate_table_cost(
    tbl: QualifiedTable,
    col_names: Sequence[str],
    counter: Callable[[str], int],
) -> int:
    cols_text = ", ".join(_format_col(tbl, name) for name in col_names)
    return counter(f"TABLE {tbl.qualified_name} ({cols_text})")


def prune_schema_for_query(
    *,
    scoped: ScopedSchemaRef,
    terminals: Sequence[str],
    column_scores: Mapping[tuple[str, str], float] | None = None,
    token_budget: int,
    token_counter: Callable[[str], int] | None = None,
) -> PrunedSchema:
    """Select highest-value optional columns within ``token_budget`` after locking mandatory closure."""
    if token_budget <= 0:
        raise ValueError("token_budget pozitif olmalıdır.")

    counter = token_counter or default_token_counter
    scores = {(t.lower(), c.lower()): float(v) for (t, c), v in (column_scores or {}).items()}
    ranked_graph = SchemaGraphRanker().rank(terminals, scoped)
    if not ranked_graph.connected:
        raise SchemaBudgetExceededError(
            ranked_graph.clarification_reason or "Zorunlu tablolar yetki kapsamı içinde bağlanamıyor."
        )

    mandatory_set = {t.lower() for t in ranked_graph.included_tables}
    tbl_map = {t.qualified_name.lower(): t for t in scoped.tables}
    edges = ranked_graph.edges

    selected_cols: dict[str, list[str]] = {}
    mandatory_tokens = 0

    for tkey in sorted(mandatory_set):
        tbl = tbl_map[tkey]
        req = _mandatory_columns(tbl, edges)
        if not req and tbl.columns:
            req.add(tbl.columns[0].name)
        ordered_req = [c.name for c in tbl.columns if c.name in req]
        selected_cols[tkey] = ordered_req
        mandatory_tokens += _estimate_table_cost(tbl, ordered_req, counter)

    if mandatory_tokens > token_budget:
        raise SchemaBudgetExceededError(
            f"Zorunlu terminal ve FK kapanışı bütçeyi aşıyor ({mandatory_tokens} > {token_budget})."
        )

    remaining_budget = token_budget - mandatory_tokens

    # Greedy score/token selection for optional columns inside scoped tables
    optional_candidates: list[tuple[float, str, str, int]] = []
    for tbl in scoped.tables:
        tkey = tbl.qualified_name.lower()
        already = set(selected_cols.get(tkey, []))
        for col in tbl.columns:
            if col.name in already:
                continue
            sc = scores.get((tkey, col.name.lower()), 0.25 if tkey in mandatory_set else 0.05)
            delta_cost = max(1, counter(_format_col(tbl, col.name)))
            if tkey not in selected_cols:
                delta_cost += max(1, counter(f"TABLE {tbl.qualified_name} ()"))
            density = sc / delta_cost
            optional_candidates.append((density, tkey, col.name, delta_cost))

    optional_candidates.sort(key=lambda item: (-item[0], item[1], item[2].lower()))

    for _density, tkey, cname, _ in optional_candidates:
        tbl = tbl_map[tkey]
        cur_cols = selected_cols.get(tkey, [])
        old_cost = _estimate_table_cost(tbl, cur_cols, counter) if cur_cols else 0
        new_cols = [*cur_cols, cname]
        new_cost = _estimate_table_cost(tbl, new_cols, counter)
        delta = new_cost - old_cost
        if delta <= remaining_budget:
            selected_cols[tkey] = new_cols
            remaining_budget -= delta

    included_entries: list[PrunedTableEntry] = []
    used_tokens = 0
    for tkey in sorted(selected_cols):
        tbl = tbl_map[tkey]
        cols_tuple = tuple(selected_cols[tkey])
        cost = _estimate_table_cost(tbl, cols_tuple, counter)
        used_tokens += cost
        included_entries.append(
            PrunedTableEntry(
                qualified_table=tbl.qualified_name,
                columns=cols_tuple,
                estimated_tokens=cost,
                is_mandatory=tkey in mandatory_set,
            )
        )

    included_lower = set(selected_cols)
    pruned = tuple(
        tbl.qualified_name
        for tbl in sorted(scoped.tables, key=lambda t: t.qualified_name.lower())
        if tbl.qualified_name.lower() not in included_lower
    )

    return PrunedSchema(
        scope_hash=scoped.scope_hash,
        included_tables=tuple(included_entries),
        pruned_tables=pruned,
        mandatory_tables=tuple(tbl_map[k].qualified_name for k in sorted(mandatory_set)),
        edges=edges,
        used_tokens=used_tokens,
        token_budget=token_budget,
    )


__all__ = [
    "PrunedSchema",
    "PrunedTableEntry",
    "SchemaBudgetExceededError",
    "prune_schema_for_query",
]
