"""Tests for V2/F9.08 offline deterministic PDF analytical report rendering."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from backend.core import AuthorizationError, ConfigError, ExecutionResult, MetricDefinition
from backend.result_engine import (
    ColumnDomainRule,
    build_kpi_card,
    build_result_provenance,
    render_analytical_pdf_report,
)


def _sample_inputs() -> tuple[ExecutionResult, object, tuple[object, ...]]:
    res = ExecutionResult(
        columns=("city", "net_sales"),
        rows=(("Ankara", Decimal("1250000.75")),),
    )
    prov = build_result_provenance(
        res,
        request_id="req-pdf-1",
        plan_hash="a" * 64,
        schema_hash="b" * 64,
        policy_hash="c" * 64,
        metric_versions=("m_net_sales@v2",),
        now=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
    )
    kpi = build_kpi_card(
        res,
        metric=MetricDefinition(
            metric_id="m_net_sales",
            name="Net Satış",
            expression="SUM(amount)",
            base_table="orders",
            version=2,
        ),
        unit="TRY",
        value_column="net_sales",
        domain_rules={
            "city": ColumnDomainRule(column_name="city", unit="text"),
            "net_sales": ColumnDomainRule(column_name="net_sales", unit="TRY"),
        },
    )
    return res, prov, (kpi,)


def test_v2_t_f9_08_01_synthetic_pdf_contains_exact_deterministic_numbers() -> None:
    """V2-T-F9.08-01: Generated local PDF contains exact formatted numbers and lineage hash."""
    res, prov, kpis = _sample_inputs()
    artifact = render_analytical_pdf_report(
        res,
        title="Bölge Net Satış Özeti",
        provenance=prov,  # type: ignore[arg-type]
        kpis=kpis,  # type: ignore[arg-type]
    )
    assert artifact.content_bytes.startswith(b"%PDF-1.4")
    assert artifact.content_bytes.rstrip().endswith(b"%%EOF")
    decoded = artifact.content_bytes.decode("latin-1")
    assert "1.250.000,75" in decoded
    assert ("a" * 64) in decoded


def test_v2_t_f9_08_02_restricted_data_or_missing_font_never_silently_falls_back() -> None:
    """V2-T-F9.08-02: Missing font raises ConfigError; restricted/denied data raises AuthorizationError."""
    res, prov, kpis = _sample_inputs()

    with pytest.raises(ConfigError):
        render_analytical_pdf_report(
            res,
            title="Test",
            provenance=prov,  # type: ignore[arg-type]
            kpis=kpis,  # type: ignore[arg-type]
            font_name="CustomMissingFont",
        )

    with pytest.raises(AuthorizationError):
        render_analytical_pdf_report(
            res,
            title="Gizli Rapor",
            provenance=prov,  # type: ignore[arg-type]
            restricted_data=True,
        )

    with pytest.raises(AuthorizationError):
        render_analytical_pdf_report(
            res,
            title="Gizli Sütun",
            provenance=prov,  # type: ignore[arg-type]
            denied_columns=("net_sales",),
        )
