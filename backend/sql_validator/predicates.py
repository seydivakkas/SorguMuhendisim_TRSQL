"""AST-normalized predicate consistency check resolving aliases and reversed operators (V2/F3.03)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect, FilterPredicate


class PredicateEvidence(Contract):
    """Comparison between expected :class:`FilterPredicate` constraints and SQL AST WHERE predicates."""

    passed: bool
    matched_predicates: tuple[str, ...] = ()
    missing_predicates: tuple[str, ...] = ()
    reason: str


_FLIP_OP = {
    "<": ">",
    "<=": ">=",
    ">": "<",
    ">=": "<=",
    "=": "=",
    "!=": "!=",
}


def _lit_str(node: exp.Expr) -> str:
    if isinstance(node, exp.Literal):
        return str(node.this)
    if isinstance(node, exp.Boolean):
        return str(bool(node.this))
    return node.sql()


def _extract_predicates(tree: exp.Expr) -> set[tuple[str, str, str]]:
    found: set[tuple[str, str, str]] = set()
    binary_ops: list[tuple[type[exp.Binary], str]] = [
        (exp.EQ, "="),
        (exp.NEQ, "!="),
        (exp.LT, "<"),
        (exp.LTE, "<="),
        (exp.GT, ">"),
        (exp.GTE, ">="),
        (exp.Like, "LIKE"),
    ]
    for cls, sym in binary_ops:
        for node in tree.find_all(cls):
            left = node.left
            right = node.right
            if isinstance(left, exp.Column) and isinstance(right, exp.Expr):
                found.add((left.name.lower(), sym, _lit_str(right).lower()))
            elif isinstance(right, exp.Column) and isinstance(left, exp.Expr) and sym in _FLIP_OP:
                found.add((right.name.lower(), _FLIP_OP[sym], _lit_str(left).lower()))

    for node in tree.find_all(exp.Is):
        if isinstance(node.this, exp.Column) and isinstance(node.expression, exp.Null):
            is_not = isinstance(node.parent, exp.Not)
            found.add((node.this.name.lower(), "IS_NOT_NULL" if is_not else "IS_NULL", ""))
    return found


def verify_predicate_consistency(
    sql: str,
    *,
    expected_predicates: Sequence[FilterPredicate],
    dialect: Dialect = Dialect.POSTGRES,
) -> PredicateEvidence:
    """Verify every ``expected_predicates`` exists consistently in SQL WHERE AST."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return PredicateEvidence(
            passed=False,
            reason="Filtre tutarlılık kontrolü için SQL ayrıştırılamadı.",
        )

    actual = _extract_predicates(tree)
    matched: list[str] = []
    missing: list[str] = []

    for pred in expected_predicates:
        cname = pred.left.column.lower()
        lit = "" if pred.right_literal is None else str(pred.right_literal).lower()
        sig = (cname, pred.op, lit)
        label = f"{cname} {pred.op} {lit}".strip()
        if sig in actual:
            matched.append(label)
        else:
            missing.append(label)

    return PredicateEvidence(
        passed=not missing,
        matched_predicates=tuple(matched),
        missing_predicates=tuple(missing),
        reason=(
            "Tüm zorunlu filtre sınırları ve operatörleri tutarlı."
            if not missing
            else f"Eksik veya çelişen filtre koşulu: {', '.join(missing)}"
        ),
    )


__all__ = [
    "PredicateEvidence",
    "verify_predicate_consistency",
]
