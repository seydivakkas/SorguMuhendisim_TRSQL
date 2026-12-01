"""Deterministic KPI Template Compiler producing SQLCandidate & RelationalTree without LLM (V2/F4.10)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from backend.core import (
    AggregateExpr,
    AggregateNode,
    ColumnRef,
    Contract,
    Dialect,
    RelationalTree,
    ScanNode,
    ScopedSchemaRef,
    SQLCandidate,
)
from backend.knowledge_base import VersionedRuleStore, tr_casefold
from backend.semantic_layer.registry import MetricRegistry, MetricVersion


class CompiledKpiPlan(Contract):
    """Deterministically compiled KPI candidate still strictly requiring L6/L7 enforcement."""

    metric_id: str
    metric_version: int = Field(ge=1)
    rule_id: str | None = None
    rule_version: int | None = None
    grain: str
    relational_tree: RelationalTree
    sql_candidate: SQLCandidate
    requires_l6_l7_approval: Literal[True] = True


class KpiTemplateMatchV2(Contract):
    """Result of deterministic KPI matching with ambiguity/grain/version abstain support."""

    matched: bool
    ambiguous: bool = False
    compiled: CompiledKpiPlan | None = None
    clarification_reason: str | None = None


def _match_approved_metrics(
    question: str,
    registry: MetricRegistry,
    *,
    tenant_id: str,
    as_of: datetime,
) -> list[MetricVersion]:
    q = tr_casefold(question)
    hits: list[MetricVersion] = []
    for metric in registry.approved_for_prompt(tenant_id, as_of=as_of):
        names = [metric.name, metric.metric_id, *metric.synonyms]
        if any(tr_casefold(n) in q for n in names if n.strip()):
            hits.append(metric)
    return hits


def _grain_matches(metric_grain: tuple[str, ...], requested: str) -> bool:
    req = requested.strip().lower()
    req_short = req.rsplit(".", 1)[-1]
    for g in metric_grain:
        gl = g.strip().lower()
        if gl == req or gl.rsplit(".", 1)[-1] == req_short:
            return True
    return False


def compile_kpi_without_llm(
    question: str,
    *,
    metric_registry: MetricRegistry,
    scoped: ScopedSchemaRef,
    requested_grain: str,
    as_of: datetime,
    rule_store: VersionedRuleStore | None = None,
    rule_term: str | None = None,
    expected_rule_version: int | None = None,
    dialect: Dialect = Dialect.POSTGRES,
) -> KpiTemplateMatchV2:
    """Compile an approved KPI template deterministically into ``SQLCandidate`` for L6/L7 validation."""
    matches = _match_approved_metrics(
        question,
        metric_registry,
        tenant_id=scoped.tenant_id,
        as_of=as_of,
    )
    if not matches:
        return KpiTemplateMatchV2(
            matched=False,
            clarification_reason="Soru için onaylı deterministik KPI tanımı bulunamadı.",
        )
    if len(matches) > 1:
        return KpiTemplateMatchV2(
            matched=False,
            ambiguous=True,
            clarification_reason=(
                "Birden fazla onaylı KPI eşleşti; netleştirme gerekiyor: "
                + ", ".join(m.metric_id for m in matches)
            ),
        )

    metric = matches[0]
    if not _grain_matches(metric.grain, requested_grain):
        return KpiTemplateMatchV2(
            matched=False,
            clarification_reason=(
                f"İstenen tane ({requested_grain}) KPI tanımı ({metric.grain}) ile uyuşmuyor."
            ),
        )

    tbl = next(
        (
            t
            for t in scoped.tables
            if t.qualified_name.lower() == metric.base_table.lower()
            or t.table_name.lower() == metric.base_table.lower()
        ),
        None,
    )
    if tbl is None:
        return KpiTemplateMatchV2(
            matched=False,
            clarification_reason="KPI temel tablosu yetki kapsamı dışında.",
        )

    req_short = requested_grain.strip().lower().rsplit(".", 1)[-1]
    grain_col = next((c.name for c in tbl.columns if c.name.lower() == req_short), None)
    if grain_col is None:
        return KpiTemplateMatchV2(
            matched=False,
            clarification_reason=f"İstenen tane sütunu kapsam içinde bulunamadı: {requested_grain}",
        )

    resolved_rule_id: str | None = None
    resolved_rule_ver: int | None = None
    where_clauses: list[str] = list(metric.filters)
    if rule_store is not None and rule_term is not None:
        resolution = rule_store.resolve(
            tenant_id=scoped.tenant_id,
            term=rule_term,
            as_of=as_of,
        )
        if resolution.conflict or resolution.active_rule is None:
            return KpiTemplateMatchV2(
                matched=False,
                ambiguous=resolution.conflict,
                clarification_reason=resolution.clarification_prompt or "Aktif iş kuralı çözümlenemedi.",
            )
        if expected_rule_version is not None and resolution.active_rule.version != expected_rule_version:
            return KpiTemplateMatchV2(
                matched=False,
                clarification_reason="İstenen iş kuralı sürümü aktif sürümle uyuşmuyor.",
            )
        resolved_rule_id = resolution.active_rule.rule_id
        resolved_rule_ver = resolution.active_rule.version
        if resolution.active_rule.sql_fragment and resolution.active_rule.sql_fragment not in where_clauses:
            where_clauses.append(resolution.active_rule.sql_fragment)

    tree = RelationalTree(
        root_id="n_agg",
        nodes=(
            ScanNode(node_id="n_scan", qualified_table=tbl.qualified_name),
            AggregateNode(
                node_id="n_agg",
                child_id="n_scan",
                group_by=(ColumnRef(table=tbl.qualified_name, column=grain_col),),
                aggregates=(
                    AggregateExpr(
                        func="SUM",
                        column=None,
                        alias=metric.metric_id,
                    ),
                ),
            ),
        ),
    )

    where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    # Identifiers come strictly from approved MetricVersion and ScopedSchemaRef objects; L6/L7 still validate.
    sql = " ".join(
        [
            f"SELECT {grain_col}, {metric.formula} AS {metric.metric_id}",
            f"FROM {tbl.qualified_name}{where_sql}",
            f"GROUP BY {grain_col}",
        ]
    )
    candidate = SQLCandidate(
        sql=sql,
        dialect=dialect,
        attempt=1,
        model_id="deterministic-kpi-compiler",
    )
    compiled = CompiledKpiPlan(
        metric_id=metric.metric_id,
        metric_version=metric.version,
        rule_id=resolved_rule_id,
        rule_version=resolved_rule_ver,
        grain=grain_col,
        relational_tree=tree,
        sql_candidate=candidate,
        requires_l6_l7_approval=True,
    )
    return KpiTemplateMatchV2(matched=True, compiled=compiled)


__all__ = [
    "CompiledKpiPlan",
    "KpiTemplateMatchV2",
    "compile_kpi_without_llm",
]
