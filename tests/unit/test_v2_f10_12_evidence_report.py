"""Tests for V2/F10.12 traceable EvidenceReport and strict HOLD blocking gates."""

from __future__ import annotations

from benchmarks.report_v2 import EvidenceArtifactRef, build_v2_evidence_report
from experiments.v2.birdturk import BIRDTURK_EXPECTED_COUNT, validate_birdturk_run
from experiments.v2.turspider import TURSPIDER_EXPECTED_COUNT, validate_turspider_run


def test_v2_t_f10_12_01_traceable_charts_table_and_go_decision() -> None:
    """V2-T-F10.12-01: Clean full runs with hashes, licenses, exact p, & CI gates emit GO report."""
    tur_ids = tuple(f"tur-{i:04d}" for i in range(TURSPIDER_EXPECTED_COUNT))
    bird_ids = tuple(f"bird-{i:04d}" for i in range(BIRDTURK_EXPECTED_COUNT))

    tur_run = validate_turspider_run(
        run_id="run-tur-clean",
        profile_name="V2-B1",
        example_ids=tur_ids,
        ex_correct=820,
    )
    bird_run = validate_birdturk_run(
        run_id="run-bird-clean",
        profile_name="V2-B2",
        example_ids=bird_ids,
        ex_correct=930,
    )
    artifacts = {
        "run-tur-clean": EvidenceArtifactRef(
            artifact_id="art-tur",
            path="experiments/v2/turspider/summary.json",
            sha256="1" * 64,
            license_compliant=True,
        ),
        "run-bird-clean": EvidenceArtifactRef(
            artifact_id="art-bird",
            path="experiments/v2/birdturk/summary.json",
            sha256="2" * 64,
            license_compliant=True,
        ),
    }

    report = build_v2_evidence_report(
        report_id="ev-2026-final",
        runs=(tur_run, bird_run),
        artifacts_by_run=artifacts,
        exact_p_values={"run-tur-clean": 0.0021, "run-bird-clean": 0.014},
        ci_gates_passed=True,
        git_dirty=False,
        limitations=("BIRDTurk yalnız eval-only kapsamındadır (CC-BY-NC-SA-4.0).",),
    )

    assert report.release_decision == "GO"
    assert report.licenses_verified is True
    assert report.blocking_reasons == ()
    assert len(report.chart_points) == 2
    assert report.chart_points[0].source_artifact_sha256 == ("1" * 64)
    assert "0.0021" in report.markdown_summary
    assert "Sınırlamalar" in report.markdown_summary


def test_v2_t_f10_12_02_and_v2_x_12_missing_data_dirty_license_or_ci_forces_hold() -> None:
    """V2-T-F10.12-02 & V2-X-12: Missing artifact, dirty run, bad license, or CI failure triggers HOLD."""
    tur_ids = tuple(f"tur-{i:04d}" for i in range(TURSPIDER_EXPECTED_COUNT))
    tur_run = validate_turspider_run(
        run_id="run-tur-dirty",
        profile_name="V2-B1",
        example_ids=tur_ids,
        ex_correct=800,
    )

    # Dirty run + missing artifact must trigger HOLD
    dirty_report = build_v2_evidence_report(
        report_id="ev-dirty",
        runs=(tur_run,),
        artifacts_by_run={},
        run_dirty_flags={"run-tur-dirty": True},
        ci_gates_passed=False,
    )
    assert dirty_report.release_decision == "HOLD"
    assert dirty_report.git_dirty is True
    assert dirty_report.ci_gates_passed is False
    assert len(dirty_report.blocking_reasons) >= 3

    # Uncompliant license triggers HOLD even when tree is clean
    bad_license_report = build_v2_evidence_report(
        report_id="ev-lic-bad",
        runs=(tur_run,),
        artifacts_by_run={
            "run-tur-dirty": EvidenceArtifactRef(
                artifact_id="art-bad",
                path="experiments/v2/turspider/summary.json",
                sha256="3" * 64,
                license_compliant=False,
            )
        },
        ci_gates_passed=True,
        git_dirty=False,
    )
    assert bad_license_report.release_decision == "HOLD"
    assert bad_license_report.licenses_verified is False
