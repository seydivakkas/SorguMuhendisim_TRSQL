"""JOIN cardinality & N:N / Cartesian double-count risk validator (V2/F3.02)."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect, QualifiedTable, ScopedSchemaRef


class JoinRisk(Contract):
    """AST-grounded join fanout and cardinality evidence."""

    passed: bool
    has_fanout_risk: bool
    cardinality_labels: tuple[str, ...] = ()
    risky_joins: tuple[str, ...] = ()
    reason: str


def _is_unique_key(table: QualifiedTable, cols: set[str]) -> bool:
    if not cols:
        return False
    pk = {c.name.lower() for c in table.columns if c.is_primary_key}
    if pk and cols == pk:
        return True
    return any(
        {c.name.lower() if hasattr(c, "name") else str(c).lower() for c in uc.columns} == cols
        for uc in table.unique_constraints
    )


def validate_join_cardinality(
    sql: str,
    *,
    scoped: ScopedSchemaRef,
    dialect: Dialect = Dialect.POSTGRES,
) -> JoinRisk:
    """Inspect JOIN edges in SQL against scoped PK/unique evidence to catch N:N or Cartesian risk."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return JoinRisk(
            passed=False,
            has_fanout_risk=True,
            reason="JOIN kardinalite kontrolü için SQL ayrıştırılamadı.",
        )

    by_name: dict[str, QualifiedTable] = {}
    for tbl in scoped.tables:
        by_name[tbl.qualified_name.lower()] = tbl
        by_name[tbl.table_name.lower()] = tbl

    alias_to_tbl: dict[str, str] = {}
    for tbl_node in tree.find_all(exp.Table):
        full = f"{tbl_node.db}.{tbl_node.name}".lower() if tbl_node.db else tbl_node.name.lower()
        alias_to_tbl[tbl_node.alias_or_name.lower()] = full
        alias_to_tbl[tbl_node.name.lower()] = full

    labels: list[str] = []
    risky: list[str] = []

    for join in tree.find_all(exp.Join):
        if (join.kind or "").upper() == "CROSS" or join.args.get("on") is None:
            risky.append(join.sql(dialect=dialect.value))
            labels.append("cartesian")
            continue

        on_expr = join.args.get("on")
        if on_expr is None:
            risky.append(join.sql(dialect=dialect.value))
            labels.append("cartesian")
            continue
        cols_by_table: dict[str, set[str]] = {}
        for eq in on_expr.find_all(exp.EQ):
            if isinstance(eq.left, exp.Column) and isinstance(eq.right, exp.Column):
                lt = alias_to_tbl.get((eq.left.table or "").lower(), (eq.left.table or "").lower())
                rt = alias_to_tbl.get((eq.right.table or "").lower(), (eq.right.table or "").lower())
                if lt:
                    cols_by_table.setdefault(lt, set()).add(eq.left.name.lower())
                if rt:
                    cols_by_table.setdefault(rt, set()).add(eq.right.name.lower())

        if len(cols_by_table) < 2:
            risky.append(join.sql(dialect=dialect.value))
            labels.append("unknown")
            continue

        unique_flags: list[bool] = []
        for tname, jcols in cols_by_table.items():
            qtbl = by_name.get(tname) or by_name.get(tname.rsplit(".", 1)[-1])
            unique_flags.append(_is_unique_key(qtbl, jcols) if qtbl is not None else False)

        unique_sides = sum(1 for u in unique_flags if u)
        if unique_sides == 2:
            labels.append("1:1")
        elif unique_sides == 1:
            labels.append("N:1")
        else:
            labels.append("N:N")
            risky.append(join.sql(dialect=dialect.value))

    has_risk = bool(risky)
    return JoinRisk(
        passed=not has_risk,
        has_fanout_risk=has_risk,
        cardinality_labels=tuple(labels),
        risky_joins=tuple(risky),
        reason=(
            "N:N veya Kartezyen çift sayım/fanout riski tespit edildi."
            if has_risk
            else "Tüm JOIN bağlantıları PK/tekil anahtar kanıtıyla doğrulandı."
        ),
    )


__all__ = [
    "JoinRisk",
    "validate_join_cardinality",
]
