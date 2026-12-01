"""Tests for V2/F4.01 — Versioned and approval-gated enterprise metric registry."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core.contracts import MetricDefinition
from backend.core.errors import ConfigError
from backend.semantic_layer import (
    ApprovalStatus,
    MetricRegistry,
    MetricVersion,
    compute_metric_source_hash,
)


def _make_metric(
    *,
    version: int,
    formula: str,
    effective_from: datetime,
    effective_to: datetime | None = None,
    approval_status: ApprovalStatus = ApprovalStatus.APPROVED,
    tenant_id: str = "t-demo",
) -> MetricVersion:
    digest = compute_metric_source_hash(
        tenant_id=tenant_id,
        metric_id="net_sales",
        version=version,
        formula=formula,
        base_table="sales",
        grain=("dealers.dealer_id",),
        unit="TRY",
        filters=("sales.status <> 'cancelled'",),
    )
    return MetricVersion(
        tenant_id=tenant_id,
        metric_id="net_sales",
        version=version,
        name="Net Satış",
        formula=formula,
        base_table="sales",
        grain=("dealers.dealer_id",),
        unit="TRY",
        filters=("sales.status <> 'cancelled'",),
        synonyms=("net ciro",),
        effective_from=effective_from,
        effective_to=effective_to,
        approval_status=approval_status,
        source_hash=digest,
    )


def test_v2_f4_01_old_and_new_versions_read_separately_and_v1_adapted() -> None:
    """V2-T-F4.01-01: Old and new versions are resolved distinctly and v1 metrics adapt cleanly."""
    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    t2 = datetime(2026, 7, 1, tzinfo=UTC)

    v1 = _make_metric(version=1, formula="SUM(total_amount)", effective_from=t1, effective_to=t2)
    v2 = _make_metric(
        version=2,
        formula="SUM(total_amount - return_amount)",
        effective_from=t2,
        effective_to=None,
    )
    reg = MetricRegistry([v1, v2])

    assert reg.get("t-demo", "net_sales", version=1).formula == "SUM(total_amount)"
    assert reg.get("t-demo", "net_sales", version=2).formula == "SUM(total_amount - return_amount)"
    assert reg.resolve_active("t-demo", "net_sales", as_of=datetime(2026, 3, 15, tzinfo=UTC)).version == 1
    assert reg.resolve_active("t-demo", "net_sales", as_of=t2).version == 2
    assert v2.to_v1_metric().version == 2

    # v1 adapter roundtrip
    v1_def = MetricDefinition(
        metric_id="gross_sales",
        name="Brüt Satış",
        expression="SUM(total_amount)",
        base_table="sales",
        version=1,
    )
    adapted = MetricRegistry.from_v1_metrics([v1_def], tenant_id="t-demo")
    assert adapted.get("t-demo", "gross_sales", version=1).to_v1_metric() == v1_def


def test_v2_f4_01_unapproved_version_excluded_from_prompt_and_overlap_rejected() -> None:
    """V2-T-F4.01-02: Draft/review/retired versions never enter prompt context; overlaps fail."""
    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    t2 = datetime(2026, 7, 1, tzinfo=UTC)

    approved_v1 = _make_metric(version=1, formula="SUM(total_amount)", effective_from=t1, effective_to=t2)
    draft_v2 = _make_metric(
        version=2,
        formula="SUM(total_amount - return_amount)",
        effective_from=t1,
        approval_status=ApprovalStatus.DRAFT,
    )
    reg = MetricRegistry([approved_v1, draft_v2])

    prompt_metrics = reg.approved_for_prompt("t-demo", as_of=datetime(2026, 4, 1, tzinfo=UTC))
    assert [m.version for m in prompt_metrics] == [1]

    with pytest.raises(ConfigError, match="Onaysız metrik"):
        draft_v2.to_v1_metric()

    # Overlapping approved version is denied
    overlapping_v3 = _make_metric(
        version=3,
        formula="SUM(total_amount)",
        effective_from=datetime(2026, 3, 1, tzinfo=UTC),
        approval_status=ApprovalStatus.APPROVED,
    )
    with pytest.raises(ConfigError, match="çakışıyor"):
        reg.register(overlapping_v3)
