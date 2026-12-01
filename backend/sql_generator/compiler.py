"""Typed RelationalTree -> safe SQL dialect compiler (V2/F2.12).

Zero raw SQL string concatenation of untrusted inputs: every identifier is
allowlist-validated and quoted, literals are escaped or parameterized, and all
compiled SQL still passes through L6 ``SQLValidator`` before reaching L7.
SQLGlot AST checks may be injected via a port without violating module
boundaries.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import Field

from backend.core import (
    AggregateExpr,
    AggregateNode,
    ColumnRef,
    Contract,
    Dialect,
    FilterNode,
    FilterPredicate,
    JoinNode,
    LimitNode,
    ProjectNode,
    RelationalTree,
    RelNode,
    ScanNode,
    ScopedSchemaRef,
    SecurityViolation,
    SortNode,
    SortSpec,
    SQLCandidate,
    TRSQLError,
)

_SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_COMPARISON_OPS: dict[str, str] = {
    "=": "=",
    "!=": "!=",
    "<": "<",
    "<=": "<=",
    ">": ">",
    ">=": ">=",
    "LIKE": "LIKE",
}
_AGG_FUNCS = frozenset({"COUNT", "SUM", "AVG", "MIN", "MAX"})
_JOIN_TYPES = frozenset({"INNER", "LEFT", "RIGHT"})


class DialectCompilationError(TRSQLError):
    """Raised when a relational IR node or operator is unsupported in the target dialect."""


class CompiledCandidate(Contract):
    """Deterministically compiled SQL candidate requiring L6 validation before L7 execution."""

    sql: str = Field(min_length=1)
    parameterized_sql: str = Field(min_length=1)
    params: tuple[str | int | float | bool, ...] = ()
    dialect: Dialect
    requires_l6_approval: Literal[True] = True
    candidate: SQLCandidate


def _validate_ident(raw: str, *, context: str) -> str:
    cleaned = raw.strip()
    if not cleaned or not _SAFE_IDENT_RE.fullmatch(cleaned):
        raise SecurityViolation(f"Geçersiz veya enjeksiyon riski taşıyan tanımlayıcı reddedildi ({context}).")
    return cleaned


def _quote_ident(ident: str, *, context: str) -> str:
    safe = _validate_ident(ident, context=context)
    return f'"{safe}"'


def _quote_table(qualified_table: str) -> str:
    parts = [p for p in qualified_table.split(".") if p != ""]
    if not parts or len(parts) > 2:
        raise SecurityViolation("Geçersiz nitelikli tablo adı reddedildi.")
    return ".".join(_quote_ident(part, context="table") for part in parts)


def _quote_column_ref(ref: ColumnRef) -> str:
    col = _quote_ident(ref.column, context="column")
    if ref.table is None:
        return col
    parts = [p for p in ref.table.split(".") if p != ""]
    if not parts or len(parts) > 2:
        raise SecurityViolation("Geçersiz sütun tablo öneki reddedildi.")
    prefix = ".".join(_quote_ident(part, context="column_table") for part in parts)
    return f"{prefix}.{col}"


def _format_literal(value: str | int | float | bool) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return repr(value)
    if "\x00" in value:
        raise SecurityViolation("String sabitinde NUL baytı reddedildi.")
    escaped = value.replace("'", "''")
    return f"'{escaped}'"


def _render_placeholder(index_1_based: int, dialect: Dialect) -> str:
    if dialect is Dialect.POSTGRES:
        return f"${index_1_based}"
    return "?"


def _validate_scoped_access(tree: RelationalTree, scoped: ScopedSchemaRef | None) -> None:
    if scoped is None:
        return
    allowed_tables = {t.qualified_name.lower(): t for t in scoped.tables}
    allowed_short = {t.table_name.lower(): t for t in scoped.tables}
    for node in tree.nodes:
        if isinstance(node, ScanNode):
            key = node.qualified_table.strip().lower()
            table_obj = allowed_tables.get(key) or allowed_short.get(key.rsplit(".", 1)[-1])
            if table_obj is None:
                raise SecurityViolation("Yetkisiz tablo erişimi derleme sırasında reddedildi.")
            if node.columns:
                valid_cols = {c.name.lower() for c in table_obj.columns}
                for col in node.columns:
                    if col.strip().lower() not in valid_cols:
                        raise SecurityViolation("Yetkisiz veya tanımsız sütun erişimi reddedildi.")


@dataclass
class _SelectFrame:
    from_clause: str
    joins: list[str] = field(default_factory=list)
    where_inline: list[str] = field(default_factory=list)
    where_param: list[str] = field(default_factory=list)
    params: list[str | int | float | bool] = field(default_factory=list)
    group_by: list[str] = field(default_factory=list)
    select_items: list[str] = field(default_factory=list)
    order_by: list[str] = field(default_factory=list)
    limit: int | None = None
    has_aggregate: bool = False
    has_projection: bool = False

    def render(self, *, parameterized: bool) -> str:
        select_expr = ", ".join(self.select_items) if self.select_items else "*"
        parts = [f"SELECT {select_expr}", f"FROM {self.from_clause}"]
        parts.extend(self.joins)
        where_list = self.where_param if parameterized else self.where_inline
        if where_list:
            parts.append("WHERE " + " AND ".join(where_list))
        if self.group_by:
            parts.append("GROUP BY " + ", ".join(self.group_by))
        if self.order_by:
            parts.append("ORDER BY " + ", ".join(self.order_by))
        if self.limit is not None:
            parts.append(f"LIMIT {self.limit}")
        return " ".join(parts)

    def needs_subquery_wrap_for(self, outer: RelNode) -> bool:
        if self.limit is not None:
            return True
        if isinstance(outer, FilterNode) and (self.has_aggregate or self.has_projection):
            return True
        return bool(
            isinstance(outer, (JoinNode, AggregateNode))
            and (self.has_aggregate or self.has_projection or self.order_by)
        )

    def wrap_as_subquery(self, alias: str) -> _SelectFrame:
        sub_sql = self.render(parameterized=False)
        quoted_alias = _quote_ident(alias, context="subquery")
        return _SelectFrame(
            from_clause=f"({sub_sql}) AS {quoted_alias}",
            params=list(self.params),
        )


def _render_aggregate(agg: AggregateExpr) -> str:
    if agg.func not in _AGG_FUNCS:
        raise DialectCompilationError(f"Desteklenmeyen toplama fonksiyonu: {agg.func}")
    alias = _quote_ident(agg.alias, context="aggregate_alias")
    if agg.column is None:
        if agg.func != "COUNT":
            raise DialectCompilationError(f"{agg.func}(*) ifadesi desteklenmiyor.")
        return f"COUNT(*) AS {alias}"
    col_sql = _quote_column_ref(agg.column)
    distinct_kw = "DISTINCT " if agg.distinct else ""
    return f"{agg.func}({distinct_kw}{col_sql}) AS {alias}"


def _render_predicate(
    pred: FilterPredicate,
    *,
    dialect: Dialect,
    params: list[str | int | float | bool],
) -> tuple[str, str]:
    col_sql = _quote_column_ref(pred.left)
    op = pred.op
    if op == "IS_NULL":
        return f"{col_sql} IS NULL", f"{col_sql} IS NULL"
    if op == "IS_NOT_NULL":
        return f"{col_sql} IS NOT NULL", f"{col_sql} IS NOT NULL"
    if op == "IN":
        if not pred.right_values:
            raise DialectCompilationError("IN yüklemi için en az bir sabit değer gereklidir.")
        inline_vals: list[str] = []
        param_vals: list[str] = []
        for v in pred.right_values:
            inline_vals.append(_format_literal(v))
            params.append(v)
            param_vals.append(_render_placeholder(len(params), dialect))
        return (
            f"{col_sql} IN ({', '.join(inline_vals)})",
            f"{col_sql} IN ({', '.join(param_vals)})",
        )
    sql_op = _COMPARISON_OPS.get(op)
    if sql_op is None:
        raise DialectCompilationError(f"Desteklenmeyen filtre operatörü: {op}")
    if pred.right_literal is None:
        raise DialectCompilationError(
            f"{op} operatörü için sağ sabit değer gereklidir; NULL için IS_NULL kullanın."
        )
    inline_lit = _format_literal(pred.right_literal)
    params.append(pred.right_literal)
    placeholder = _render_placeholder(len(params), dialect)
    return f"{col_sql} {sql_op} {inline_lit}", f"{col_sql} {sql_op} {placeholder}"


def _compile_subtree(
    node_id: str,
    by_id: dict[str, RelNode],
    *,
    dialect: Dialect,
    sub_counter: list[int],
) -> _SelectFrame:
    node: Any = by_id[node_id]

    if isinstance(node, ScanNode):
        table_sql = _quote_table(node.qualified_table)
        from_clause = (
            f"{table_sql} AS {_quote_ident(node.alias, context='table_alias')}" if node.alias else table_sql
        )
        select_items: list[str] = []
        if node.columns:
            prefix = _quote_ident(node.alias, context="table_alias") if node.alias else table_sql
            select_items = [f"{prefix}.{_quote_ident(col, context='scan_column')}" for col in node.columns]
        return _SelectFrame(from_clause=from_clause, select_items=select_items)

    if isinstance(node, FilterNode):
        frame = _compile_subtree(node.child_id, by_id, dialect=dialect, sub_counter=sub_counter)
        if frame.needs_subquery_wrap_for(node):
            sub_counter[0] += 1
            frame = frame.wrap_as_subquery(f"sub_{sub_counter[0]}")
        for pred in node.predicates:
            inline_p, param_p = _render_predicate(pred, dialect=dialect, params=frame.params)
            frame.where_inline.append(inline_p)
            frame.where_param.append(param_p)
        return frame

    if isinstance(node, ProjectNode):
        frame = _compile_subtree(node.child_id, by_id, dialect=dialect, sub_counter=sub_counter)
        items = [_quote_column_ref(col) for col in node.columns]
        items.extend(_render_aggregate(agg) for agg in node.aggregates)
        if not items:
            raise DialectCompilationError("Boş projeksiyon düğümü derlenemez.")
        frame.select_items = items
        frame.has_projection = True
        return frame

    if isinstance(node, AggregateNode):
        frame = _compile_subtree(node.child_id, by_id, dialect=dialect, sub_counter=sub_counter)
        if frame.needs_subquery_wrap_for(node):
            sub_counter[0] += 1
            frame = frame.wrap_as_subquery(f"sub_{sub_counter[0]}")
        group_cols = [_quote_column_ref(c) for c in node.group_by]
        agg_items = [_render_aggregate(agg) for agg in node.aggregates]
        frame.group_by = group_cols
        frame.select_items = [*group_cols, *agg_items]
        frame.has_aggregate = True
        return frame

    if isinstance(node, JoinNode):
        if node.join_type not in _JOIN_TYPES:
            raise DialectCompilationError(f"Desteklenmeyen JOIN türü: {node.join_type}")
        if len(node.left_on) != len(node.right_on):
            raise DialectCompilationError("JOIN sol/sağ anahtar sayısı eşleşmiyor.")
        left_frame = _compile_subtree(node.left_id, by_id, dialect=dialect, sub_counter=sub_counter)
        right_node = by_id[node.right_id]
        on_parts = [
            f"{_quote_column_ref(l_ref)} = {_quote_column_ref(r_ref)}"
            for l_ref, r_ref in zip(node.left_on, node.right_on, strict=True)
        ]
        if isinstance(right_node, ScanNode):
            right_sql = _quote_table(right_node.qualified_table)
            if right_node.alias:
                right_sql = f"{right_sql} AS {_quote_ident(right_node.alias, context='join_alias')}"
        else:
            right_frame = _compile_subtree(node.right_id, by_id, dialect=dialect, sub_counter=sub_counter)
            sub_counter[0] += 1
            r_alias = f"sub_{sub_counter[0]}"
            right_sql = (
                f"({right_frame.render(parameterized=False)}) AS "
                f"{_quote_ident(r_alias, context='join_subquery')}"
            )
            left_frame.params.extend(right_frame.params)
        left_frame.joins.append(f"{node.join_type} JOIN {right_sql} ON {' AND '.join(on_parts)}")
        return left_frame

    if isinstance(node, SortNode):
        frame = _compile_subtree(node.child_id, by_id, dialect=dialect, sub_counter=sub_counter)
        orders: list[str] = []
        for item in node.order_by:
            if isinstance(item.column, ColumnRef):
                target = _quote_column_ref(item.column)
            else:
                target = _quote_ident(item.column, context="order_alias")
            orders.append(f"{target} {item.direction.value.upper()}")
        frame.order_by = orders
        return frame

    if isinstance(node, LimitNode):
        frame = _compile_subtree(node.child_id, by_id, dialect=dialect, sub_counter=sub_counter)
        frame.limit = node.limit
        return frame

    raise DialectCompilationError(f"Desteklenmeyen ilişkisel cebir düğümü: {type(node).__name__}")


def compile_relational_tree(
    tree: RelationalTree,
    *,
    dialect: Dialect,
    scoped: ScopedSchemaRef | None = None,
    ast_port: Callable[[str, Dialect], bool] | None = None,
    model_id: str = "deterministic_compiler",
) -> CompiledCandidate:
    """Compile a typed ``RelationalTree`` into dialect SQL without raw unsafe string concatenation."""
    _validate_scoped_access(tree, scoped)
    by_id: dict[str, RelNode] = {n.node_id: n for n in tree.nodes}
    frame = _compile_subtree(tree.root_id, by_id, dialect=dialect, sub_counter=[0])
    sql = frame.render(parameterized=False)
    parameterized_sql = frame.render(parameterized=True)

    if ast_port is not None and not ast_port(sql, dialect):
        raise DialectCompilationError("Derlenen SQL hedef lehçe AST portundan geçemedi.")

    candidate = SQLCandidate(
        sql=sql,
        dialect=dialect,
        model_id=model_id,
        attempt=1,
    )
    return CompiledCandidate(
        sql=sql,
        parameterized_sql=parameterized_sql,
        params=tuple(frame.params),
        dialect=dialect,
        requires_l6_approval=True,
        candidate=candidate,
    )


def sort_spec(column: ColumnRef | str, direction: str = "desc") -> SortSpec:
    """Helper preserving strict mypy compatibility when constructing ``SortSpec``."""
    from backend.core import SortDirection

    return SortSpec(column=column, direction=SortDirection(direction))


__all__ = [
    "CompiledCandidate",
    "DialectCompilationError",
    "compile_relational_tree",
    "sort_spec",
]
