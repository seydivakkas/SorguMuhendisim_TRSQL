"""Tests for V2/F2.02 typed cycle-free Relational Algebra IR."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core import (
    AggregateExpr,
    AggregateNode,
    ColumnRef,
    FilterNode,
    FilterPredicate,
    LimitNode,
    RelationalTree,
    ScanNode,
    SortDirection,
    SortNode,
    SortSpec,
)


def test_v2_t_f2_02_01_valid_relational_tree_round_trips_cleanly() -> None:
    """V2-T-F2.02-01: Valid Scan->Filter->Aggregate->Sort->Limit IR round-trips via JSON."""
    tree = RelationalTree(
        root_id="n_limit",
        nodes=(
            ScanNode(node_id="n_scan", qualified_table="sales.orders", alias="o"),
            FilterNode(
                node_id="n_filter",
                child_id="n_scan",
                predicates=(
                    FilterPredicate(
                        left=ColumnRef(table="o", column="city"),
                        op="=",
                        right_literal="Ankara",
                    ),
                ),
            ),
            AggregateNode(
                node_id="n_agg",
                child_id="n_filter",
                group_by=(ColumnRef(table="o", column="dealer_id"),),
                aggregates=(
                    AggregateExpr(
                        func="SUM",
                        column=ColumnRef(table="o", column="amount"),
                        alias="net_sales",
                    ),
                ),
            ),
            SortNode(
                node_id="n_sort",
                child_id="n_agg",
                order_by=(SortSpec(column="net_sales", direction=SortDirection.DESC),),
            ),
            LimitNode(node_id="n_limit", child_id="n_sort", limit=5),
        ),
    )

    encoded = tree.model_dump_json()
    decoded = RelationalTree.model_validate_json(encoded)
    assert decoded == tree
    assert decoded.root_id == "n_limit"


def test_v2_t_f2_02_02_rejects_cycles_and_arbitrary_raw_sql_nodes() -> None:
    """V2-T-F2.02-02: Cyclic references and raw/unsupported node kinds fail validation."""
    with pytest.raises(ValidationError):
        RelationalTree(
            root_id="n_a",
            nodes=(
                FilterNode(
                    node_id="n_a",
                    child_id="n_b",
                    predicates=(FilterPredicate(left=ColumnRef(column="x"), op="IS_NOT_NULL"),),
                ),
                FilterNode(
                    node_id="n_b",
                    child_id="n_a",
                    predicates=(FilterPredicate(left=ColumnRef(column="y"), op="IS_NULL"),),
                ),
            ),
        )

    with pytest.raises(ValidationError):
        RelationalTree.model_validate(
            {
                "root_id": "n_raw",
                "nodes": [{"kind": "raw_sql", "node_id": "n_raw", "sql": "SELECT * FROM pg_shadow"}],
            }
        )
