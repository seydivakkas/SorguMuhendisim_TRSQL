"""Kleene 3-valued NULL semantics & NOT IN NULL-trap validator (V2/F3.06)."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect


class NullSemanticsEvidence(Contract):
    """Audit outcome checking NULL comparison operators and NOT IN NULL-trap safety."""

    passed: bool
    uses_is_null: bool = False
    has_not_in_null_risk: bool = False
    risks: tuple[str, ...] = ()
    reason: str


def validate_null_semantics(
    sql: str,
    *,
    dialect: Dialect = Dialect.POSTGRES,
) -> NullSemanticsEvidence:
    """Detect ``= NULL``, ``!= NULL``, and unguarded ``NOT IN (SELECT ...)`` 3VL risks."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return NullSemanticsEvidence(
            passed=False,
            risks=("parse_error",),
            reason="NULL semantiği kontrolü için SQL ayrıştırılamadı.",
        )

    risks: list[str] = []
    uses_is_null = False
    has_not_in_risk = False

    for eq in tree.find_all(exp.EQ):
        if isinstance(eq.left, exp.Null) or isinstance(eq.right, exp.Null):
            risks.append("SQL'de '= NULL' her zaman UNKNOWN döner; IS NULL kullanın.")

    for neq in tree.find_all(exp.NEQ):
        if isinstance(neq.left, exp.Null) or isinstance(neq.right, exp.Null):
            risks.append("SQL'de '!= NULL' / '<> NULL' UNKNOWN döner; IS NOT NULL kullanın.")

    for is_node in tree.find_all(exp.Is):
        if isinstance(is_node.expression, exp.Null):
            uses_is_null = True

    for in_node in tree.find_all(exp.In):
        is_negated = isinstance(in_node.parent, exp.Not)
        if not is_negated:
            continue
        query_arg = in_node.args.get("query")
        if isinstance(query_arg, exp.Expr):
            has_is_not_null_guard = any(
                (
                    isinstance(is_node.expression, exp.Null)
                    and (bool(is_node.args.get("negate")) or isinstance(is_node.parent, exp.Not))
                )
                for is_node in query_arg.find_all(exp.Is)
            ) or any(
                isinstance(not_node.this, exp.Is) and isinstance(not_node.this.expression, exp.Null)
                for not_node in query_arg.find_all(exp.Not)
            )
            if not has_is_not_null_guard:
                has_not_in_risk = True
                risks.append(
                    "NOT IN (SELECT ...) alt sorgusunda NULL olasılığı tüm sonucu boş bırakabilir "
                    "(IS NOT NULL veya NOT EXISTS kullanın)."
                )
        else:
            for expr in in_node.expressions:
                if isinstance(expr, exp.Null):
                    has_not_in_risk = True
                    risks.append("NOT IN (...) listesinde açık NULL ifadesi 3VL hatası doğurur.")

    passed = not risks
    return NullSemanticsEvidence(
        passed=passed,
        uses_is_null=uses_is_null,
        has_not_in_null_risk=has_not_in_risk,
        risks=tuple(risks),
        reason="Kleene 3VL NULL semantiği güvenli." if passed else "; ".join(risks),
    )


__all__ = [
    "NullSemanticsEvidence",
    "validate_null_semantics",
]
