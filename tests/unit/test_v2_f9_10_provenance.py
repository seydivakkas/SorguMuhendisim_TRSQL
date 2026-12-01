"""Tests for V2/F9.10 deterministic provenance, secret/hidden redaction, and partial warnings."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core import AuthorizationError, ExecutionResult
from backend.result_engine import build_result_provenance, compute_plan_hash


def test_v2_t_f9_10_01_provenance_links_report_to_hashes_and_metrics() -> None:
    """V2-T-F9.10-01: Provenance captures request, plan, schema, policy, and metric versions."""
    res = ExecutionResult(columns=("city", "total"), rows=(("Ankara", 100),), truncated=False)
    ts = datetime(2026, 5, 1, 14, 0, tzinfo=UTC)
    prov = build_result_provenance(
        res,
        request_id="req-001",
        plan_hash=compute_plan_hash('SELECT city, SUM(amount) FROM "orders" GROUP BY city'),
        schema_hash="a" * 64,
        policy_hash="b" * 64,
        metric_versions=("m_net_sales@v2",),
        source_labels=("orders.amount", "orders.city"),
        now=ts,
    )
    assert prov.request_id == "req-001"
    assert prov.metric_versions == ("m_net_sales@v2",)
    assert prov.is_complete_result is True
    assert prov.completeness_notice is None
    assert prov.lineage_labels == ("orders.amount", "orders.city")
    assert prov.generated_at == ts


def test_v2_t_f9_10_02_and_v2_x_10_redacts_hidden_dsn_flags_partial_and_blocks_export() -> None:
    """V2-T-F9.10-02 & V2-X-10: Redacts denied columns/DSNs, warns partial totals, blocks denied export."""
    res = ExecutionResult(columns=("city", "total"), rows=(("Ankara", 100),), truncated=True)
    prov = build_result_provenance(
        res,
        request_id="req-002",
        plan_hash="c" * 64,
        schema_hash="a" * 64,
        policy_hash="b" * 64,
        source_labels=(
            "orders.city",
            "customers.tc_kimlik",
            "postgresql://user:secret@prod-db:5432/erp",
        ),
        denied_columns=("customers.tc_kimlik",),
    )
    assert prov.lineage_labels == ("orders.city",)
    assert prov.redacted_sources_count == 2
    assert prov.is_complete_result is False
    assert prov.completeness_notice is not None

    with pytest.raises(AuthorizationError):
        build_result_provenance(
            res,
            request_id="req-003",
            plan_hash="c" * 64,
            schema_hash="a" * 64,
            policy_hash="b" * 64,
            export_requested=True,
            export_allowed=False,
        )
