"""Duplicate & fan-out double-counting detector across fact tables (V2/F3.07)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect


class FanoutEvidence(Contract):
    """Result verifying pre-aggregation before joining independent fact tables."""

    passed: bool
    has_double_count_risk: bool
    pre_aggregated_ctes: tuple[str, ...] = ()
    joined_fact_tables: tuple[str, ...] = ()
    reason: str


def detect_fanout_and_double_count(
    sql: str,
    *,
    fact_tables: Sequence[str],
    dialect: Dialect = Dialect.POSTGRES,
) -> FanoutEvidence:
    """Allow CTE pre-aggregated fact grains; reject direct unaggregated multi-fact joins."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return FanoutEvidence(
            passed=False,
            has_double_count_risk=True,
            reason="Çift sayım/fanout kontrolü için SQL ayrıştırılamadı.",
        )

    fact_set = {f.strip().lower() for f in fact_tables if f.strip()}
    fact_short = {f.rsplit(".", 1)[-1] for f in fact_set}

    pre_agg_ctes: list[str] = []
    for cte in tree.find_all(exp.CTE):
        has_group_or_agg = bool(list(cte.find_all(exp.Group))) or bool(list(cte.find_all(exp.AggFunc)))
        if has_group_or_agg and cte.alias_or_name:
            pre_agg_ctes.append(cte.alias_or_name.lower())

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE) if c.alias_or_name}

    # Check outer SELECT FROM/JOIN direct unaggregated fact references
    main_select = tree if isinstance(tree, exp.Select) else tree.this
    direct_facts: list[str] = []
    if isinstance(main_select, exp.Expr):
        for node in main_select.find_all(exp.Table):
            # Ignore tables inside CTE definitions
            parent = node.parent
            inside_cte = False
            while parent is not None:
                if isinstance(parent, exp.CTE):
                    inside_cte = True
                    break
                parent = parent.parent
            if inside_cte:
                continue
            full = f"{node.db}.{node.name}".lower() if node.db else node.name.lower()
            short = node.name.lower()
            if full in cte_names or short in cte_names:
                continue
            if full in fact_set or short in fact_short:
                direct_facts.append(full)

    has_multi_fact = len(set(direct_facts)) >= 2
    return FanoutEvidence(
        passed=not has_multi_fact,
        has_double_count_risk=has_multi_fact,
        pre_aggregated_ctes=tuple(pre_agg_ctes),
        joined_fact_tables=tuple(sorted(set(direct_facts))),
        reason=(
            "Bağımsız birden fazla olgu (fact) tablosu ön toplama olmadan doğrudan birleştirilemez."
            if has_multi_fact
            else "Ön toplama veya tekil olgu tanesi doğrulandı; çift sayım riski yok."
        ),
    )


__all__ = [
    "FanoutEvidence",
    "detect_fanout_and_double_count",
]
