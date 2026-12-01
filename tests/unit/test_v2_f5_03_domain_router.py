"""Tests for V2/F5.03 — Domain-aware Router and gold dataset ID isolation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.contracts import Intent
from backend.orchestration import DomainAwareRouter, RoutingFeatures, RoutingTarget


def test_v2_f5_03_routes_enterprise_kpi_to_template_or_hati() -> None:
    """V2-T-F5.03-01: Approved KPI routes to template; enterprise queries route to Hati."""
    router = DomainAwareRouter()

    kpi_decision = router.route(
        RoutingFeatures(
            intent=Intent.AGGREGATE,
            domain="enterprise",
            has_approved_kpi_template=True,
            table_count=2,
            confidence_score=0.90,
        )
    )
    assert kpi_decision.target is RoutingTarget.KPI_TEMPLATE

    ent_decision = router.route(
        RoutingFeatures(
            intent=Intent.COMPARISON,
            domain="enterprise",
            has_approved_kpi_template=False,
            table_count=3,
            confidence_score=0.80,
        )
    )
    assert ent_decision.target is RoutingTarget.HATI_ACCURATE
    assert ent_decision.profile_id == "hati-enterprise"

    fast_decision = router.route(
        RoutingFeatures(
            intent=Intent.LOOKUP,
            domain="general",
            has_approved_kpi_template=False,
            table_count=1,
            confidence_score=0.85,
        )
    )
    assert fast_decision.target is RoutingTarget.XIYAN_FAST


def test_v2_f5_03_gold_dataset_id_cannot_enter_production_routing_features() -> None:
    """V2-T-F5.03-02: Unknown gold/benchmark dataset identifier is rejected by RoutingFeatures."""
    with pytest.raises(ValidationError):
        RoutingFeatures(
            intent=Intent.LOOKUP,
            domain="general",
            dataset_id="turspider_dev",  # type: ignore[call-arg]
        )
