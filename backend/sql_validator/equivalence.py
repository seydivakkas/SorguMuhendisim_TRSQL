"""Conservative SQL AST equivalence checker (PROVEN / DIFFERENT / UNKNOWN) (V2/F3.09)."""

from __future__ import annotations

from typing import Literal

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect

EquivalenceStatus = Literal["PROVEN", "DIFFERENT", "UNKNOWN"]


class EquivalenceVerdict(Contract):
    """Conservative AST equivalence decision never overclaiming across outer-join/NULL traps."""

    status: EquivalenceStatus
    canonical_left: str
    canonical_right: str
    reason: str


def _has_outer_join_or_null_sensitivity(tree: exp.Expr) -> bool:
    for join in tree.find_all(exp.Join):
        if (join.side or "").upper() in {"LEFT", "RIGHT", "FULL"}:
            return True
    return any(isinstance(in_node.parent, exp.Not) for in_node in tree.find_all(exp.In))


def _strip_select_aliases(tree: exp.Expr) -> exp.Expr:
    cloned = tree.copy()
    alias_to_tbl: dict[str, str] = {}
    for tbl in cloned.find_all(exp.Table):
        full = f"{tbl.db}.{tbl.name}".lower() if tbl.db else tbl.name.lower()
        if tbl.alias:
            alias_to_tbl[tbl.alias.lower()] = full
            tbl.set("alias", None)
    for col in cloned.find_all(exp.Column):
        if col.table and col.table.lower() in alias_to_tbl:
            mapped = alias_to_tbl[col.table.lower()]
            parts = mapped.split(".")
            col.set("table", exp.to_identifier(parts[-1]))
    for sel in cloned.find_all(exp.Select):
        new_exprs = [proj.this if isinstance(proj, exp.Alias) else proj for proj in sel.expressions]
        sel.set("expressions", new_exprs)
    return cloned


def check_sql_equivalence(
    left_sql: str,
    right_sql: str,
    *,
    dialect: Dialect = Dialect.POSTGRES,
) -> EquivalenceVerdict:
    """Compare two queries canonically on the safe subset; outer joins or NULL traps return UNKNOWN."""
    try:
        t_left = sqlglot.parse_one(left_sql, read=dialect.value)
        t_right = sqlglot.parse_one(right_sql, read=dialect.value)
    except (ParseError, TokenError):
        return EquivalenceVerdict(
            status="UNKNOWN",
            canonical_left="",
            canonical_right="",
            reason="Sorgulardan biri ayrıştırılamadı.",
        )

    c_left = _strip_select_aliases(t_left).sql(dialect=dialect.value).lower()
    c_right = _strip_select_aliases(t_right).sql(dialect=dialect.value).lower()

    if c_left == c_right:
        return EquivalenceVerdict(
            status="PROVEN",
            canonical_left=c_left,
            canonical_right=c_right,
            reason="Kanonik AST (takma ad soyutlaması sonrası) birebir eşleşiyor.",
        )

    if _has_outer_join_or_null_sensitivity(t_left) or _has_outer_join_or_null_sensitivity(t_right):
        return EquivalenceVerdict(
            status="UNKNOWN",
            canonical_left=c_left,
            canonical_right=c_right,
            reason="Outer join veya NULL duyarlı dönüştürme kanıtlanamadığı için UNKNOWN döndü.",
        )

    return EquivalenceVerdict(
        status="DIFFERENT",
        canonical_left=c_left,
        canonical_right=c_right,
        reason="Güvenli alt kümede kanonik AST yapıları farklı.",
    )


__all__ = [
    "EquivalenceStatus",
    "EquivalenceVerdict",
    "check_sql_equivalence",
]
