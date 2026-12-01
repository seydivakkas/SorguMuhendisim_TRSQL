"""Projection correctness & unauthorized column check via SQLGlot AST (V2/F3.01)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect, ScopedSchemaRef


class SemanticCheckEvidence(Contract):
    """AST-grounded projection verification against expected fields and ``ScopedSchemaRef``."""

    passed: bool
    expected_columns: tuple[str, ...]
    actual_columns: tuple[str, ...]
    missing_columns: tuple[str, ...] = ()
    forbidden_columns: tuple[str, ...] = ()
    reason: str


def _resolve_alias_map(tree: exp.Expr) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for tbl in tree.find_all(exp.Table):
        full = f"{tbl.db}.{tbl.name}".lower() if tbl.db else tbl.name.lower()
        aliases[full] = tbl.name.lower()
        if tbl.alias:
            aliases[tbl.alias.lower()] = full
        aliases[tbl.name.lower()] = full
    return aliases


def verify_projection_correctness(
    sql: str,
    *,
    expected_columns: Sequence[str],
    scoped: ScopedSchemaRef,
    dialect: Dialect = Dialect.POSTGRES,
) -> SemanticCheckEvidence:
    """Verify SELECT projections match ``expected_columns`` (alias-insensitive) and stay in scope."""
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return SemanticCheckEvidence(
            passed=False,
            expected_columns=tuple(expected_columns),
            actual_columns=(),
            reason="Sorgu projeksiyon doğrulaması için ayrıştırılamadı.",
        )

    aliases = _resolve_alias_map(tree)
    allowed_cols: set[tuple[str, str]] = set()
    allowed_col_names: set[str] = set()
    for tbl in scoped.tables:
        for col in tbl.columns:
            allowed_cols.add((tbl.qualified_name.lower(), col.name.lower()))
            allowed_cols.add((tbl.table_name.lower(), col.name.lower()))
            allowed_col_names.add(col.name.lower())

    actual_sources: list[str] = []
    forbidden: list[str] = []

    select_expr = tree if isinstance(tree, exp.Select) else tree.find(exp.Select)
    if select_expr is None:
        return SemanticCheckEvidence(
            passed=False,
            expected_columns=tuple(expected_columns),
            actual_columns=(),
            reason="SELECT ifadesi bulunamadı.",
        )

    for proj in select_expr.expressions:
        target = proj.this if isinstance(proj, exp.Alias) else proj
        if isinstance(target, exp.Star):
            forbidden.append("*")
            continue
        cols = list(target.find_all(exp.Column)) if not isinstance(target, exp.Column) else [target]
        for col_node in cols:
            cname = col_node.name.lower()
            tref = col_node.table.lower() if col_node.table else ""
            resolved_tbl = aliases.get(tref, tref) if tref else ""
            if resolved_tbl:
                short_tbl = resolved_tbl.rsplit(".", 1)[-1]
                if (resolved_tbl, cname) not in allowed_cols and (short_tbl, cname) not in allowed_cols:
                    forbidden.append(f"{resolved_tbl}.{cname}")
                actual_sources.append(f"{resolved_tbl}.{cname}")
                actual_sources.append(f"{short_tbl}.{cname}")
                actual_sources.append(cname)
            else:
                if cname not in allowed_col_names:
                    forbidden.append(cname)
                actual_sources.append(cname)

    if forbidden:
        return SemanticCheckEvidence(
            passed=False,
            expected_columns=tuple(expected_columns),
            actual_columns=tuple(dict.fromkeys(actual_sources)),
            forbidden_columns=tuple(dict.fromkeys(forbidden)),
            reason="Yetki kapsamı dışında veya yasaklı çıktı sütunu tespit edildi.",
        )

    actual_set = {a.lower() for a in actual_sources}
    missing = [
        exp_col
        for exp_col in expected_columns
        if exp_col.strip().lower() not in actual_set
        and exp_col.strip().lower().rsplit(".", 1)[-1] not in actual_set
    ]
    if missing:
        return SemanticCheckEvidence(
            passed=False,
            expected_columns=tuple(expected_columns),
            actual_columns=tuple(dict.fromkeys(actual_sources)),
            missing_columns=tuple(missing),
            reason=f"Beklenen çıktı sütunları eksik: {', '.join(missing)}",
        )

    return SemanticCheckEvidence(
        passed=True,
        expected_columns=tuple(expected_columns),
        actual_columns=tuple(dict.fromkeys(actual_sources)),
        reason="Projeksiyon alanları beklenen kapsam ve sütunlarla uyumlu.",
    )


__all__ = [
    "SemanticCheckEvidence",
    "verify_projection_correctness",
]
