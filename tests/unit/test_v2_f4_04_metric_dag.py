"""Tests for V2/F4.04 — Metric Dependency DAG and cycle rejection."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core.errors import ConfigError
from backend.semantic_layer import (
    ApprovalStatus,
    MetricVersion,
    build_metric_dag,
    compute_metric_source_hash,
)


def _metric(metric_id: str, deps: tuple[str, ...] = ()) -> MetricVersion:
    digest = compute_metric_source_hash(
        tenant_id="t-demo",
        metric_id=metric_id,
        version=1,
        formula=f"SUM({metric_id})",
        base_table="sales",
        grain=("dealers.dealer_id",),
        unit="TRY",
        filters=(),
    )
    return MetricVersion(
        tenant_id="t-demo",
        metric_id=metric_id,
        version=1,
        name=metric_id,
        formula=f"SUM({metric_id})",
        base_table="sales",
        grain=("dealers.dealer_id",),
        unit="TRY",
        dependencies=deps,
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approval_status=ApprovalStatus.APPROVED,
        source_hash=digest,
    )


def test_v2_f4_04_orders_net_sales_dependencies_topologically() -> None:
    """V2-T-F4.04-01: Dependencies (gross_sales, returns) precede derived net_sales."""
    gross = _metric("gross_sales")
    returns = _metric("returns")
    net_sales = _metric("net_sales", deps=("gross_sales", "returns"))

    dag = build_metric_dag([net_sales, returns, gross])
    order = dag.evaluation_order
    assert order.index("gross_sales") < order.index("net_sales")
    assert order.index("returns") < order.index("net_sales")
    assert dag.dependencies_of("net_sales") == ("gross_sales", "returns")


def test_v2_f4_04_rejects_cycles_and_missing_dependencies() -> None:
    """V2-T-F4.04-02: Cyclic or missing metric dependencies are rejected."""
    a = _metric("metric_a", deps=("metric_b",))
    b = _metric("metric_b", deps=("metric_a",))
    with pytest.raises(ConfigError, match="döngü"):
        build_metric_dag([a, b])

    orphan = _metric("metric_c", deps=("nonexistent_base",))
    with pytest.raises(ConfigError, match="tanımsız bağımlılığa"):
        build_metric_dag([orphan])
