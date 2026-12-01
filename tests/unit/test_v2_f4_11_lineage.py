"""Tests for V2/F4.11 RBAC-scoped metadata lineage DAG."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.knowledge_base import RuleVersion, compute_rule_source_hash
from backend.semantic_layer import (
    ApprovalStatus,
    MetricVersion,
    build_metric_lineage,
    compute_metric_source_hash,
)


def _setup() -> tuple[MetricVersion, RuleVersion, SchemaSnapshotV2]:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="secret_cost", data_type="DECIMAL(12,2)", nullable=False),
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
    m_hash = compute_metric_source_hash(
        tenant_id="tenant-acme",
        metric_id="net_sales",
        version=1,
        formula="SUM(amount)",
        base_table="sales.orders",
        grain=("city",),
        unit="TRY",
        filters=(),
    )
    metric = MetricVersion(
        tenant_id="tenant-acme",
        metric_id="net_sales",
        version=1,
        name="Net Satış",
        formula="SUM(amount)",
        base_table="sales.orders",
        grain=("city",),
        unit="TRY",
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approval_status=ApprovalStatus.APPROVED,
        source_hash=m_hash,
    )
    r_hash = compute_rule_source_hash(
        tenant_id="tenant-acme",
        rule_id="excl_cancel",
        version=1,
        term="net satış",
        definition="İptaller hariç",
        sql_fragment="status <> 'cancelled'",
        scope="global",
    )
    rule = RuleVersion(
        tenant_id="tenant-acme",
        rule_id="excl_cancel",
        version=1,
        term="net satış",
        definition="İptaller hariç",
        sql_fragment="status <> 'cancelled'",
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approved=True,
        source_hash=r_hash,
    )
    return metric, rule, snap


def test_v2_t_f4_11_01_authorized_net_sales_lineage_shows_columns_and_rules() -> None:
    """V2-T-F4.11-01: Authorized caller views full column -> rule -> metric lineage DAG."""
    metric, rule, snap = _setup()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
        denied_columns=("sales.orders.secret_cost",),
    )
    scoped = scope_schema_v2(snap, auth)

    dag = build_metric_lineage(
        metric,
        source_columns=[("sales.orders", "amount")],
        scoped=scoped,
        rules=[rule],
    )
    labels = {n.label for n in dag.nodes}
    assert "sales.orders.amount" in labels
    assert "net satış" in labels
    assert "Net Satış" in labels
    assert dag.redacted_sources_count == 0
    assert len(dag.edges) == 2


def test_v2_t_f4_11_02_hides_denied_source_column_names_from_lineage() -> None:
    """V2-T-F4.11-02: Denied column source names never appear in client LineageGraph."""
    metric, rule, snap = _setup()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
        denied_columns=("sales.orders.secret_cost",),
    )
    scoped = scope_schema_v2(snap, auth)

    dag = build_metric_lineage(
        metric,
        source_columns=[("sales.orders", "amount"), ("sales.orders", "secret_cost")],
        scoped=scoped,
        rules=[rule],
    )
    assert dag.redacted_sources_count == 1
    assert all("secret_cost" not in n.label for n in dag.nodes)
