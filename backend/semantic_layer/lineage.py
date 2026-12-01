"""RBAC-scoped directed metadata lineage DAG from columns and rules to metrics (V2/F4.11)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import Contract, ScopedSchemaRef
from backend.knowledge_base import RuleVersion
from backend.semantic_layer.registry import MetricVersion


class LineageNode(Contract):
    """Single visible node in a metric lineage DAG (forbidden sources never enter)."""

    node_id: str = Field(min_length=1)
    kind: Literal["column", "rule", "metric"]
    label: str = Field(min_length=1)
    version: int | None = None


class LineageEdge(Contract):
    """Directed edge between source and target lineage nodes."""

    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    relation: Literal["feeds", "governs"]


class LineageGraph(Contract):
    """Authorized directed lineage graph hiding unauthorized underlying tables/columns."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    metric_id: str = Field(min_length=1)
    metric_version: int = Field(ge=1)
    nodes: tuple[LineageNode, ...]
    edges: tuple[LineageEdge, ...]
    redacted_sources_count: int = Field(ge=0)


def build_metric_lineage(
    metric: MetricVersion,
    *,
    source_columns: Sequence[tuple[str, str]],
    scoped: ScopedSchemaRef,
    rules: Sequence[RuleVersion] = (),
) -> LineageGraph:
    """Build directed lineage DAG exposing only sources visible inside ``scoped``."""
    visible_cols: dict[tuple[str, str], tuple[str, str]] = {}
    for tbl in scoped.tables:
        for col in tbl.columns:
            visible_cols[(tbl.qualified_name.lower(), col.name.lower())] = (tbl.qualified_name, col.name)
            visible_cols[(tbl.table_name.lower(), col.name.lower())] = (tbl.qualified_name, col.name)

    metric_node_id = f"metric:{metric.metric_id}@v{metric.version}"
    nodes: list[LineageNode] = [
        LineageNode(
            node_id=metric_node_id,
            kind="metric",
            label=metric.name,
            version=metric.version,
        )
    ]
    edges: list[LineageEdge] = []
    redacted = 0

    for tname, cname in source_columns:
        matched = visible_cols.get((tname.strip().lower(), cname.strip().lower()))
        if matched is None:
            redacted += 1
            continue
        qtable, col_label = matched
        col_node_id = f"col:{qtable}.{col_label}"
        nodes.append(LineageNode(node_id=col_node_id, kind="column", label=f"{qtable}.{col_label}"))
        edges.append(LineageEdge(source_id=col_node_id, target_id=metric_node_id, relation="feeds"))

    for rule in rules:
        if not rule.approved or rule.tenant_id != scoped.tenant_id:
            continue
        rule_node_id = f"rule:{rule.rule_id}@v{rule.version}"
        nodes.append(
            LineageNode(
                node_id=rule_node_id,
                kind="rule",
                label=rule.term,
                version=rule.version,
            )
        )
        edges.append(LineageEdge(source_id=rule_node_id, target_id=metric_node_id, relation="governs"))

    return LineageGraph(
        scope_hash=scoped.scope_hash,
        metric_id=metric.metric_id,
        metric_version=metric.version,
        nodes=tuple(nodes),
        edges=tuple(edges),
        redacted_sources_count=redacted,
    )


__all__ = [
    "LineageEdge",
    "LineageGraph",
    "LineageNode",
    "build_metric_lineage",
]
