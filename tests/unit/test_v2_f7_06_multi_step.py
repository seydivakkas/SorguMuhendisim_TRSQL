"""Tests for V2/F7.06 bounded multi-step analytic DAG planning."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    FilterNode,
    FilterPredicate,
    QualifiedTable,
    RelationalTree,
    ScanNode,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import (
    AnalyticStepSpec,
    MultiStepBudgetError,
    MultiStepCycleError,
    build_analytic_plan_dag,
    compile_typed_logical_plan,
)


def _plan_for_period(plan_id: str, start_date: str) -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="order_date", data_type="DATE", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(orders,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (orders,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped = scope_schema_v2(snap, auth)
    tree = RelationalTree(
        root_id="f",
        nodes=(
            ScanNode(node_id="s", qualified_table="sales.orders", columns=("order_date", "amount")),
            FilterNode(
                node_id="f",
                child_id="s",
                predicates=(
                    FilterPredicate(
                        left=ColumnRef(table="sales.orders", column="order_date"),
                        op=">=",
                        right_literal=start_date,
                    ),
                ),
            ),
        ),
    )
    return compile_typed_logical_plan(plan_id=plan_id, tree=tree, scoped=scoped)


def test_v2_t_f7_06_01_two_period_comparison_dag_builds_cleanly() -> None:
    """V2-T-F7.06-01: Two-period comparison DAG orders dependencies and minimizes columns."""
    p_q1 = _plan_for_period("p-q1", "2026-01-01")
    p_q2 = _plan_for_period("p-q2", "2026-04-01")
    p_cmp = _plan_for_period("p-cmp", "2026-01-01")

    dag = build_analytic_plan_dag(
        "dag-yoy",
        steps=(
            AnalyticStepSpec(step_id="q1", plan=p_q1, minimized_columns=("amount",)),  # type: ignore[arg-type]
            AnalyticStepSpec(step_id="q2", plan=p_q2, minimized_columns=("amount",)),  # type: ignore[arg-type]
            AnalyticStepSpec(
                step_id="compare",
                depends_on=("q1", "q2"),
                plan=p_cmp,  # type: ignore[arg-type]
                minimized_columns=("order_date", "amount"),
            ),
        ),
        max_steps_budget=4,
    )
    assert dag.execution_order == ("q1", "q2", "compare")
    assert dag.intermediate_minimized is True


def test_v2_t_f7_06_02_cycle_or_budget_overflow_stops_safely() -> None:
    """V2-T-F7.06-02: Dependency cycle or budget overflow raises deterministic error."""
    p1 = _plan_for_period("p-1", "2026-01-01")
    p2 = _plan_for_period("p-2", "2026-02-01")

    with pytest.raises(MultiStepCycleError):
        build_analytic_plan_dag(
            "dag-cycle",
            steps=(
                AnalyticStepSpec(step_id="a", depends_on=("b",), plan=p1, minimized_columns=("amount",)),  # type: ignore[arg-type]
                AnalyticStepSpec(step_id="b", depends_on=("a",), plan=p2, minimized_columns=("amount",)),  # type: ignore[arg-type]
            ),
        )

    with pytest.raises(MultiStepBudgetError):
        build_analytic_plan_dag(
            "dag-over",
            steps=(
                AnalyticStepSpec(step_id="s1", plan=p1, minimized_columns=("amount",)),  # type: ignore[arg-type]
                AnalyticStepSpec(step_id="s2", plan=p2, minimized_columns=("amount",)),  # type: ignore[arg-type]
            ),
            max_steps_budget=1,
        )
