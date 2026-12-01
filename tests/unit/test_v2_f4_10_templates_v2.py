"""Tests for V2/F4.10 deterministic KPI compiler and V2-X-08 L6/L7 enforcement."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshot,
    SchemaSnapshotV2,
    TableInfo,
    Verdict,
    compute_schema_hash_v2,
)
from backend.knowledge_base import RuleVersion, VersionedRuleStore, compute_rule_source_hash
from backend.policy_engine import PolicyEngine
from backend.semantic_layer import (
    ApprovalStatus,
    MetricRegistry,
    MetricVersion,
    compile_kpi_without_llm,
    compute_metric_source_hash,
)
from backend.sql_validator import SQLValidator


def _setup_env() -> tuple[MetricRegistry, VersionedRuleStore, SchemaSnapshotV2, AuthContext, datetime]:
    as_of = datetime(2026, 5, 15, tzinfo=UTC)
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
            ColumnInfo(name="status", data_type="TEXT", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.SQLITE,
        tables=(orders,),
        schema_hash=compute_schema_hash_v2(Dialect.SQLITE, (orders,)),
        captured_at=as_of,
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("orders",),
    )

    m_hash = compute_metric_source_hash(
        tenant_id="tenant-acme",
        metric_id="net_sales",
        version=1,
        formula="SUM(amount)",
        base_table="orders",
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
        base_table="orders",
        grain=("city",),
        unit="TRY",
        filters=(),
        synonyms=("net ciro",),
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approval_status=ApprovalStatus.APPROVED,
        source_hash=m_hash,
    )
    registry = MetricRegistry([metric])

    r_hash = compute_rule_source_hash(
        tenant_id="tenant-acme",
        rule_id="active_orders_only",
        version=2,
        term="aktif sipariş",
        definition="İptaller hariç",
        sql_fragment="status <> 'cancelled'",
        scope="global",
    )
    rule = RuleVersion(
        tenant_id="tenant-acme",
        rule_id="active_orders_only",
        version=2,
        term="aktif sipariş",
        definition="İptaller hariç",
        sql_fragment="status <> 'cancelled'",
        scope="global",
        precedence=10,
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approved=True,
        source_hash=r_hash,
    )
    rules = VersionedRuleStore([rule])
    return registry, rules, snap, auth, as_of


def test_v2_t_f4_10_01_compiles_known_kpi_without_llm_and_passes_l6_l7() -> None:
    """V2-T-F4.10-01 & V2-X-08: Approved KPI emits SQLCandidate + Tree without LLM; L6/L7 required."""
    registry, rules, snap_v2, auth, as_of = _setup_env()
    scoped = scope_schema_v2(snap_v2, auth)

    res = compile_kpi_without_llm(
        "Şehre göre net satış nedir?",
        metric_registry=registry,
        scoped=scoped,
        requested_grain="city",
        as_of=as_of,
        rule_store=rules,
        rule_term="aktif sipariş",
        expected_rule_version=2,
        dialect=Dialect.SQLITE,
    )
    assert res.matched is True
    assert res.compiled is not None
    assert res.compiled.requires_l6_l7_approval is True
    assert res.compiled.rule_version == 2
    assert "SUM(amount) AS net_sales" in res.compiled.sql_candidate.sql
    assert "status <> 'cancelled'" in res.compiled.sql_candidate.sql

    # V2-X-08 invariant: deterministic candidate goes cleanly through SQLValidator + PolicyEngine
    snap_v1 = SchemaSnapshot(
        dialect=Dialect.SQLITE,
        tables=(TableInfo(name="orders", columns=snap_v2.tables[0].columns),),
    )
    report = SQLValidator().validate(res.compiled.sql_candidate, snap_v1, auth)
    assert report.verdict is Verdict.APPROVED
    approved = PolicyEngine().approve(report, auth)
    assert "SELECT" in approved.sql


def test_v2_t_f4_10_02_blocks_mismatched_grain_or_rule_version() -> None:
    """V2-T-F4.10-02: Wrong grain or stale rule version refuses to compile candidate."""
    registry, rules, snap_v2, auth, as_of = _setup_env()
    scoped = scope_schema_v2(snap_v2, auth)

    wrong_grain = compile_kpi_without_llm(
        "Net satış nedir?",
        metric_registry=registry,
        scoped=scoped,
        requested_grain="branch",
        as_of=as_of,
        dialect=Dialect.SQLITE,
    )
    assert wrong_grain.matched is False
    assert wrong_grain.compiled is None

    wrong_rule = compile_kpi_without_llm(
        "Şehre göre net satış nedir?",
        metric_registry=registry,
        scoped=scoped,
        requested_grain="city",
        as_of=as_of,
        rule_store=rules,
        rule_term="aktif sipariş",
        expected_rule_version=1,
        dialect=Dialect.SQLITE,
    )
    assert wrong_rule.matched is False
    assert wrong_rule.compiled is None
