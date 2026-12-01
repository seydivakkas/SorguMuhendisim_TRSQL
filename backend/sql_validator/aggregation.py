"""Aggregation & JOIN fanout duplicate-counting semantic validator (V2/F3.04)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect, QualifiedTable, ScopedSchemaRef


class AggregateEvidence(Contract):
    """Audit result verifying DISTINCT entity counting and join amplification safety."""

    passed: bool
    distinct_count_used: bool
    has_join_amplification: bool
    issues: tuple[str, ...] = ()
    reason: str


def _is_unique_join_side(table: QualifiedTable, col_name: str) -> bool:
    pk = {c.name.lower() for c in table.columns if c.is_primary_key}
    if {col_name.lower()} == pk:
        return True
    return any({c.lower() for c in uc.columns} == {col_name.lower()} for uc in table.unique_constraints)


def validate_aggregation_semantics(
    sql: str,
    *,
    scoped: ScopedSchemaRef,
    distinct_entity_columns: Sequence[str] = (),
    dialect: Dialect = Dialect.POSTGRES,
) -> AggregateEvidence:
    """Detect inflated COUNT/SUM after 1:N JOINs unless DISTINCT entity key is aggregated."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return AggregateEvidence(
            passed=False,
            distinct_count_used=False,
            has_join_amplification=False,
            issues=("parse_error",),
            reason="Toplulaştırma semantiği kontrolü için SQL ayrıştırılamadı.",
        )

    by_name: dict[str, QualifiedTable] = {}
    for tbl in scoped.tables:
        by_name[tbl.qualified_name.lower()] = tbl
        by_name[tbl.table_name.lower()] = tbl

    alias_map: dict[str, str] = {}
    for tnode in tree.find_all(exp.Table):
        full = f"{tnode.db}.{tnode.name}".lower() if tnode.db else tnode.name.lower()
        alias_map[tnode.alias_or_name.lower()] = full
        alias_map[tnode.name.lower()] = full

    has_amplifying_join = False
    for join in tree.find_all(exp.Join):
        on_expr = join.args.get("on")
        if on_expr is None:
            has_amplifying_join = True
            break
        joined_tbl_node = join.this if isinstance(join.this, exp.Table) else None
        if joined_tbl_node is None:
            continue
        jname = (
            f"{joined_tbl_node.db}.{joined_tbl_node.name}".lower()
            if joined_tbl_node.db
            else joined_tbl_node.name.lower()
        )
        jtbl = by_name.get(jname) or by_name.get(jname.rsplit(".", 1)[-1])
        if jtbl is None:
            continue
        for eq in on_expr.find_all(exp.EQ):
            if isinstance(eq.left, exp.Column) and isinstance(eq.right, exp.Column):
                lt = alias_map.get((eq.left.table or "").lower(), "")
                rt = alias_map.get((eq.right.table or "").lower(), "")
                if lt == jname and not _is_unique_join_side(jtbl, eq.left.name):
                    has_amplifying_join = True
                if rt == jname and not _is_unique_join_side(jtbl, eq.right.name):
                    has_amplifying_join = True

    entity_targets = {c.strip().lower().rsplit(".", 1)[-1] for c in distinct_entity_columns if c.strip()}
    distinct_used = False
    issues: list[str] = []

    for cnt in tree.find_all(exp.Count):
        inner = cnt.this
        is_distinct = isinstance(inner, exp.Distinct)
        if is_distinct:
            distinct_used = True
            continue
        if has_amplifying_join:
            if isinstance(inner, exp.Star):
                issues.append("1:N JOIN sonrası DISTINCT olmadan COUNT(*) tekrarlı sayım üretir.")
            elif isinstance(inner, exp.Column) and (
                not entity_targets or inner.name.lower() in entity_targets
            ):
                issues.append(f"1:N JOIN sonrası '{inner.name}' üzerinde COUNT(DISTINCT ...) zorunludur.")

    passed = not issues
    return AggregateEvidence(
        passed=passed,
        distinct_count_used=distinct_used,
        has_join_amplification=has_amplifying_join,
        issues=tuple(issues),
        reason=("Toplulaştırma ve DISTINCT sayım semantiği doğrulandı." if passed else "; ".join(issues)),
    )


__all__ = [
    "AggregateEvidence",
    "validate_aggregation_semantics",
]
