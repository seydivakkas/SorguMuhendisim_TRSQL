"""Typed, cycle-free relational algebra IR contracts (V2/F2.02)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from backend.core.contracts import Contract, SortDirection


class ColumnRef(Contract):
    """Typed column reference without raw SQL concatenation."""

    table: str | None = None
    column: str = Field(min_length=1)


class FilterPredicate(Contract):
    """Structured predicate specification supporting SQL 3-valued NULL logic."""

    left: ColumnRef
    op: Literal["=", "!=", "<", "<=", ">", ">=", "IS_NULL", "IS_NOT_NULL", "IN", "LIKE"]
    right_literal: str | int | float | bool | None = None
    right_values: tuple[str | int | float, ...] = ()


class AggregateExpr(Contract):
    """Typed aggregate function projection specification."""

    func: Literal["COUNT", "SUM", "AVG", "MIN", "MAX"]
    column: ColumnRef | None = None
    distinct: bool = False
    alias: str = Field(min_length=1)


class SortSpec(Contract):
    """Typed ORDER BY expression item."""

    column: ColumnRef | str
    direction: SortDirection = SortDirection.DESC


class ScanNode(Contract):
    """Relation leaf node scanning a single authorized table."""

    kind: Literal["scan"] = "scan"
    node_id: str = Field(min_length=1)
    qualified_table: str = Field(min_length=1)
    alias: str | None = None
    columns: tuple[str, ...] = ()


class FilterNode(Contract):
    """Selection operator ``sigma_pred`` over a single child node."""

    kind: Literal["filter"] = "filter"
    node_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    predicates: tuple[FilterPredicate, ...] = Field(min_length=1)


class ProjectNode(Contract):
    """Projection operator ``pi_cols`` over a single child node."""

    kind: Literal["project"] = "project"
    node_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    columns: tuple[ColumnRef, ...] = ()
    aggregates: tuple[AggregateExpr, ...] = ()


class JoinNode(Contract):
    """Binary FK join operator connecting left and right relations."""

    kind: Literal["join"] = "join"
    node_id: str = Field(min_length=1)
    left_id: str = Field(min_length=1)
    right_id: str = Field(min_length=1)
    join_type: Literal["INNER", "LEFT", "RIGHT"] = "INNER"
    left_on: tuple[ColumnRef, ...] = Field(min_length=1)
    right_on: tuple[ColumnRef, ...] = Field(min_length=1)


class AggregateNode(Contract):
    """Grouping and aggregation operator ``gamma_group,agg``."""

    kind: Literal["aggregate"] = "aggregate"
    node_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    group_by: tuple[ColumnRef, ...] = ()
    aggregates: tuple[AggregateExpr, ...] = Field(min_length=1)


class SortNode(Contract):
    """Ordering operator ``tau_order``."""

    kind: Literal["sort"] = "sort"
    node_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    order_by: tuple[SortSpec, ...] = Field(min_length=1)


class LimitNode(Contract):
    """Row limit operator ``limit_k`` enforcing positive upper cap."""

    kind: Literal["limit"] = "limit"
    node_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    limit: int = Field(gt=0)


RelNode = Annotated[
    ScanNode | FilterNode | ProjectNode | JoinNode | AggregateNode | SortNode | LimitNode,
    Field(discriminator="kind"),
]


def _child_ids(node: RelNode) -> tuple[str, ...]:
    if isinstance(node, ScanNode):
        return ()
    if isinstance(node, JoinNode):
        return (node.left_id, node.right_id)
    return (node.child_id,)


class RelationalTree(Contract):
    """Acyclic, DAG-verified tree of typed relational algebra nodes."""

    root_id: str = Field(min_length=1)
    nodes: tuple[RelNode, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_acyclic_tree(self) -> RelationalTree:
        by_id: dict[str, RelNode] = {}
        for node in self.nodes:
            if node.node_id in by_id:
                raise ValueError(f"Yinelenen düğüm kimliği: {node.node_id}")
            by_id[node.node_id] = node

        if self.root_id not in by_id:
            raise ValueError(f"Kök düğüm bulunamadı: {self.root_id}")

        for node in self.nodes:
            for cid in _child_ids(node):
                if cid not in by_id:
                    raise ValueError(f"Eksik alt düğüm referansı: {node.node_id} -> {cid}")

        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(nid: str) -> None:
            if nid in visiting:
                raise ValueError(f"İlişkisel ağaçta döngü tespit edildi: {nid}")
            if nid in visited:
                return
            visiting.add(nid)
            for cid in _child_ids(by_id[nid]):
                dfs(cid)
            visiting.remove(nid)
            visited.add(nid)

        dfs(self.root_id)
        return self

    def node(self, node_id: str) -> RelNode | None:
        return next((n for n in self.nodes if n.node_id == node_id), None)


__all__ = [
    "AggregateExpr",
    "AggregateNode",
    "ColumnRef",
    "FilterNode",
    "FilterPredicate",
    "JoinNode",
    "LimitNode",
    "ProjectNode",
    "RelNode",
    "RelationalTree",
    "ScanNode",
    "SortNode",
    "SortSpec",
]
