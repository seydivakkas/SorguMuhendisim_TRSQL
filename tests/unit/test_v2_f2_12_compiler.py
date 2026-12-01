"""Tests for V2/F2.12 SQL dialect compiler (parity + rejection of unsupported/injected IR)."""

from __future__ import annotations

import sqlite3

import pytest
import sqlglot

from backend.core import (
    AggregateExpr,
    AggregateNode,
    ColumnRef,
    Dialect,
    FilterNode,
    FilterPredicate,
    JoinNode,
    LimitNode,
    RelationalTree,
    ScanNode,
    SecurityViolation,
    SortDirection,
    SortNode,
    SortSpec,
)
from backend.sql_generator import (
    DialectCompilationError,
    compile_relational_tree,
)


def _sample_tree() -> RelationalTree:
    return RelationalTree(
        root_id="limit",
        nodes=(
            ScanNode(node_id="scan_orders", qualified_table="orders", alias="o"),
            ScanNode(node_id="scan_customers", qualified_table="customers", alias="c"),
            JoinNode(
                node_id="join_oc",
                left_id="scan_orders",
                right_id="scan_customers",
                join_type="INNER",
                left_on=(ColumnRef(table="o", column="customer_id"),),
                right_on=(ColumnRef(table="c", column="id"),),
            ),
            FilterNode(
                node_id="filter_paid",
                child_id="join_oc",
                predicates=(
                    FilterPredicate(
                        left=ColumnRef(table="o", column="status"),
                        op="=",
                        right_literal="paid",
                    ),
                ),
            ),
            AggregateNode(
                node_id="agg_city",
                child_id="filter_paid",
                group_by=(ColumnRef(table="c", column="city"),),
                aggregates=(
                    AggregateExpr(
                        func="SUM",
                        column=ColumnRef(table="o", column="amount"),
                        alias="total_amount",
                    ),
                ),
            ),
            SortNode(
                node_id="sort_total",
                child_id="agg_city",
                order_by=(SortSpec(column="total_amount", direction=SortDirection.DESC),),
            ),
            LimitNode(node_id="limit", child_id="sort_total", limit=5),
        ),
    )


def test_v2_t_f2_12_01_sqlite_and_postgres_dialect_parity() -> None:
    """V2-T-F2.12-01 & V2-X-05: SQLite and Postgres compilations parse validly and yield equal results."""
    tree = _sample_tree()
    sqlite_compiled = compile_relational_tree(tree, dialect=Dialect.SQLITE)
    pg_compiled = compile_relational_tree(tree, dialect=Dialect.POSTGRES)

    assert sqlite_compiled.requires_l6_approval is True
    assert pg_compiled.requires_l6_approval is True
    assert sqlite_compiled.params == ("paid",)
    assert "$1" in pg_compiled.parameterized_sql
    assert "?" in sqlite_compiled.parameterized_sql

    # Execute both rendered SQL queries after dialect parsing in SQLite to verify identical semantics
    parsed_sqlite = sqlglot.parse_one(sqlite_compiled.sql, read=Dialect.SQLITE.value).sql(dialect="sqlite")
    parsed_pg_to_sqlite = sqlglot.transpile(pg_compiled.sql, read="postgres", write="sqlite")[0]

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, city TEXT NOT NULL)")
    conn.execute(
        "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, status TEXT, amount REAL)"
    )
    conn.executemany(
        "INSERT INTO customers (id, city) VALUES (?, ?)",
        [(1, "Ankara"), (2, "Istanbul"), (3, "Izmir")],
    )
    conn.executemany(
        "INSERT INTO orders (id, customer_id, status, amount) VALUES (?, ?, ?, ?)",
        [
            (1, 1, "paid", 120.0),
            (2, 1, "cancelled", 999.0),
            (3, 2, "paid", 350.0),
            (4, 3, "paid", 200.0),
        ],
    )

    rows_sqlite = conn.execute(parsed_sqlite).fetchall()
    rows_pg = conn.execute(parsed_pg_to_sqlite).fetchall()
    assert rows_sqlite == [("Istanbul", 350.0), ("Izmir", 200.0), ("Ankara", 120.0)]
    assert rows_sqlite == rows_pg


def test_v2_t_f2_12_02_rejects_identifier_injection_and_unsupported_nodes() -> None:
    """V2-T-F2.12-02 & V2-X-05: Identifier injection and unsupported nodes/ports are rejected."""
    malicious_tree = RelationalTree(
        root_id="scan",
        nodes=(
            ScanNode(
                node_id="scan",
                qualified_table="orders; DROP TABLE users;--",
                columns=("id",),
            ),
        ),
    )
    with pytest.raises(SecurityViolation):
        compile_relational_tree(malicious_tree, dialect=Dialect.POSTGRES)

    bad_join_tree = RelationalTree(
        root_id="join",
        nodes=(
            ScanNode(node_id="l", qualified_table="orders"),
            ScanNode(node_id="r", qualified_table="customers"),
            JoinNode(
                node_id="join",
                left_id="l",
                right_id="r",
                join_type="INNER",
                left_on=(ColumnRef(table="orders", column="customer_id"),),
                right_on=(
                    ColumnRef(table="customers", column="id"),
                    ColumnRef(table="customers", column="tenant_id"),
                ),
            ),
        ),
    )
    with pytest.raises(DialectCompilationError):
        compile_relational_tree(bad_join_tree, dialect=Dialect.SQLITE)

    tree = _sample_tree()
    with pytest.raises(DialectCompilationError):
        compile_relational_tree(
            tree,
            dialect=Dialect.POSTGRES,
            ast_port=lambda _sql, _d: False,
        )
