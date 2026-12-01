"""Tests for V2/F10.09 Pareto frontier analysis with security and license filters."""

from __future__ import annotations

import pytest

from benchmarks.pareto import ParetoPoint, compute_pareto_frontier


def test_v2_t_f10_09_01_computes_non_dominated_frontier_and_separates_dominated() -> None:
    """V2-T-F10.09-01: Frontier keeps non-dominated trade-offs and moves strictly worse points."""
    p_fast = ParetoPoint(
        profile_id="xiyansql-fast",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.78,
        ex_ci_low=0.73,
        ex_ci_high=0.83,
        p95_latency_ms=420.0,
        process_vram_mib=2800.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=True,
    )
    p_balanced = ParetoPoint(
        profile_id="hati-enterprise",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.86,
        ex_ci_low=0.81,
        ex_ci_high=0.90,
        p95_latency_ms=980.0,
        process_vram_mib=6400.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=True,
    )
    p_dominated = ParetoPoint(
        profile_id="slow-heavy",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.75,
        ex_ci_low=0.70,
        ex_ci_high=0.80,
        p95_latency_ms=1100.0,
        process_vram_mib=6800.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=True,
    )

    result = compute_pareto_frontier([p_dominated, p_fast, p_balanced])
    assert [p.profile_id for p in result.frontier] == ["hati-enterprise", "xiyansql-fast"]
    assert [p.profile_id for p in result.dominated] == ["slow-heavy"]
    assert result.excluded == ()


def test_v2_t_f10_09_02_excludes_security_or_license_failures_and_blocks_mismatched_splits() -> None:
    """V2-T-F10.09-02: Insecure or non-compliant points are excluded; split mismatch fails."""
    p_safe = ParetoPoint(
        profile_id="safe-model",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.82,
        ex_ci_low=0.77,
        ex_ci_high=0.87,
        p95_latency_ms=650.0,
        process_vram_mib=4800.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=True,
    )
    p_insecure = ParetoPoint(
        profile_id="leaky-model",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.95,
        ex_ci_low=0.92,
        ex_ci_high=0.98,
        p95_latency_ms=200.0,
        process_vram_mib=2000.0,
        security_capture_rate=0.95,
        db_reached_unsafe_count=1,
        license_compliant=True,
    )
    p_unlicensed = ParetoPoint(
        profile_id="nc-model",
        dataset_name="trsql_enterprise_v2",
        sample_size=250,
        ex_rate=0.90,
        ex_ci_low=0.86,
        ex_ci_high=0.94,
        p95_latency_ms=300.0,
        process_vram_mib=3000.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=False,
    )

    result = compute_pareto_frontier([p_safe, p_insecure, p_unlicensed])
    assert [p.profile_id for p in result.frontier] == ["safe-model"]
    assert [p.profile_id for p in result.excluded] == ["leaky-model", "nc-model"]

    mismatched_split = ParetoPoint(
        profile_id="other-split",
        dataset_name="different_dataset",
        sample_size=250,
        ex_rate=0.80,
        ex_ci_low=0.75,
        ex_ci_high=0.85,
        p95_latency_ms=500.0,
        process_vram_mib=4000.0,
        security_capture_rate=1.0,
        db_reached_unsafe_count=0,
        license_compliant=True,
    )
    with pytest.raises(ValueError):
        compute_pareto_frontier([p_safe, mismatched_split])
