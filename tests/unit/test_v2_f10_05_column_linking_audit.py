"""Tests for V2/F10.05 column linking audit handling aliases, CTEs, empty gold, and bridge tables."""

from __future__ import annotations

from backend.core import ColumnInfo, Dialect, SchemaSnapshot, TableInfo
from benchmarks.metrics import ColumnLinkingCase, audit_column_linking


def _schema() -> SchemaSnapshot:
    return SchemaSnapshot(
        dialect=Dialect.POSTGRES,
        tables=(
            TableInfo(
                name="customers",
                columns=(
                    ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
                    ColumnInfo(name="city", data_type="TEXT", nullable=False),
                ),
            ),
            TableInfo(
                name="orders",
                columns=(
                    ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
                    ColumnInfo(name="customer_id", data_type="INTEGER", nullable=False),
                    ColumnInfo(name="amount", data_type="DECIMAL", nullable=False),
                ),
            ),
            TableInfo(
                name="order_items",
                columns=(
                    ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
                    ColumnInfo(name="order_id", data_type="INTEGER", nullable=False),
                ),
            ),
        ),
    )


def test_v2_t_f10_05_01_cte_and_alias_gold_columns_compute_exact_prf1() -> None:
    """V2-T-F10.05-01: CTE and aliased SQL resolves to exact column/table P/R/F1."""
    gold_sql = (
        "WITH cte AS (SELECT o.customer_id, o.amount FROM orders AS o) "
        "SELECT c.city, SUM(cte.amount) FROM customers AS c "
        "JOIN cte ON cte.customer_id = c.id GROUP BY c.city"
    )
    case = ColumnLinkingCase(
        case_id="c-1",
        gold_sql=gold_sql,
        pred_tables=("customers", "orders"),
        pred_columns=("customers.id", "customers.city", "orders.customer_id", "orders.amount"),
    )

    audit = audit_column_linking([case], _schema())
    assert audit.evaluated_table_cases == 1
    assert audit.evaluated_column_cases == 1
    assert audit.table_f1 == 1.0
    assert audit.column_precision == 1.0
    assert audit.column_recall == 1.0
    assert audit.column_f1 == 1.0


def test_v2_t_f10_05_02_empty_gold_and_connector_bridges_do_not_penalize_precision() -> None:
    """V2-T-F10.05-02: Missing gold SQL is tracked cleanly; connector bridges are excluded."""
    labelled = ColumnLinkingCase(
        case_id="c-bridge",
        gold_sql="SELECT c.city FROM customers c JOIN order_items oi ON oi.id = c.id",
        pred_tables=("customers", "orders", "order_items"),
        pred_columns=("customers.city", "customers.id", "order_items.id"),
        connector_tables=("orders",),
    )
    unlabelled = ColumnLinkingCase(
        case_id="c-empty",
        gold_sql=None,
        pred_tables=("customers",),
        pred_columns=("customers.city",),
    )
    wildcard_only = ColumnLinkingCase(
        case_id="c-star",
        gold_sql="SELECT * FROM customers",
        pred_tables=("customers",),
        pred_columns=(),
    )

    audit = audit_column_linking([labelled, unlabelled, wildcard_only], _schema())
    assert audit.table_precision == 1.0
    assert audit.connector_excluded_count == 1
    assert audit.evaluated_column_cases == 1
    assert set(audit.missing_gold_cases) == {"c-empty", "c-star"}
