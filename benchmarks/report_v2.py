"""Automated traceable V2 EvidenceReport builder enforcing clean, hash, & CI HOLD (V2/F10.12)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import Field

from backend.core import Contract
from experiments.v2 import BenchmarkRun

ReleaseEvidenceDecision = Literal["GO", "HOLD"]


class EvidenceArtifactRef(Contract):
    """Raw artifact provenance reference with verified SHA-256 and license compliance."""

    artifact_id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license_compliant: bool
    kind: Literal["dataset", "model", "benchmark_summary", "ci_log", "gate_report"] = "benchmark_summary"


class MetricTableRow(Contract):
    """Traceable benchmark table row retaining N/A and exact p-values."""

    run_id: str
    dataset_name: str
    profile_name: str
    evaluated_count: int = Field(ge=0)
    ex_rate: float | None
    ex_display: str
    exact_p_value: float | None = None
    tsa_rate: float | None = None
    source_artifact_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceChartPoint(Contract):
    """Chart data point strictly linked back to a run ID and raw artifact SHA-256."""

    label: str
    value: float | None
    source_run_id: str
    source_artifact_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceReport(Contract):
    """Final GO/HOLD release evidence bundle preventing dirty or incomplete runs from passing."""

    report_id: str = Field(min_length=1)
    release_decision: ReleaseEvidenceDecision
    git_dirty: bool
    ci_gates_passed: bool
    licenses_verified: bool
    table_rows: tuple[MetricTableRow, ...]
    chart_points: tuple[EvidenceChartPoint, ...]
    artifact_checksums: dict[str, str]
    limitations: tuple[str, ...]
    blocking_reasons: tuple[str, ...]
    markdown_summary: str


def build_v2_evidence_report(
    *,
    report_id: str,
    runs: Sequence[BenchmarkRun],
    artifacts_by_run: Mapping[str, EvidenceArtifactRef],
    run_dirty_flags: Mapping[str, bool] | None = None,
    exact_p_values: Mapping[str, float] | None = None,
    tsa_rates: Mapping[str, float] | None = None,
    ci_gates_passed: bool = True,
    git_dirty: bool = False,
    limitations: Sequence[str] = (),
) -> EvidenceReport:
    """Assemble a traceable V2 EvidenceReport; any missing data, dirty run, license, or CI gap forces HOLD."""
    dirty_map = dict(run_dirty_flags or {})
    p_map = dict(exact_p_values or {})
    tsa_map = dict(tsa_rates or {})

    blocking: list[str] = []
    if not runs:
        blocking.append("Hiçbir V2 benchmark koşusu sağlanmadı.")

    if git_dirty or any(dirty_map.get(r.run_id, False) for r in runs):
        blocking.append("Dirty Git çalışma ağacındaki koşu release kanıtı olarak kabul edilmez.")

    if not ci_gates_passed:
        blocking.append("CI veya G1–G8 kalite kapılarından biri başarısız/eksik.")

    rows: list[MetricTableRow] = []
    points: list[EvidenceChartPoint] = []
    checksums: dict[str, str] = {}
    all_licenses_ok = True

    for run in runs:
        art = artifacts_by_run.get(run.run_id)
        if art is None:
            all_licenses_ok = False
            blocking.append(f"Eksik ham artifact/checksum verisi: {run.run_id}")
            continue

        if not art.license_compliant:
            all_licenses_ok = False
            blocking.append(f"Lisans uyumluluğu doğrulanmadı: {art.artifact_id}")

        if not run.is_full_dataset:
            blocking.append(
                f"Tam kapsamlı olmayan deney release kanıtı sayılmaz ({run.run_id}: "
                f"{run.evaluated_count}/{run.expected_count})."
            )

        checksums[art.artifact_id] = art.sha256
        ex_display = f"{run.ex_rate * 100:.2f}%" if run.ex_rate is not None else "N/A"
        p_val = p_map.get(run.run_id)
        tsa_val = tsa_map.get(run.run_id)

        rows.append(
            MetricTableRow(
                run_id=run.run_id,
                dataset_name=run.dataset_name,
                profile_name=run.profile_name,
                evaluated_count=run.evaluated_count,
                ex_rate=run.ex_rate,
                ex_display=ex_display,
                exact_p_value=p_val,
                tsa_rate=tsa_val,
                source_artifact_sha256=art.sha256,
            )
        )
        points.append(
            EvidenceChartPoint(
                label=f"{run.profile_name} ({run.dataset_name})",
                value=run.ex_rate,
                source_run_id=run.run_id,
                source_artifact_sha256=art.sha256,
            )
        )

    decision: ReleaseEvidenceDecision = "GO" if not blocking else "HOLD"

    md_lines = [
        f"# TRSQL V2 Kanıt Raporu — {report_id}",
        f"- **Release Kararı:** `{decision}`",
        f"- **CI Kapıları:** `{'PASS' if ci_gates_passed else 'FAIL'}`",
        "",
        "| Run ID | Veri Kümesi | Profil | N | EX | Exact p | Artifact SHA-256 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for row in rows:
        p_txt = f"{row.exact_p_value:.4g}" if row.exact_p_value is not None else "N/A"
        md_lines.append(
            f"| {row.run_id} | {row.dataset_name} | {row.profile_name} | {row.evaluated_count} | "
            f"{row.ex_display} | {p_txt} | `{row.source_artifact_sha256[:12]}…` |"
        )
    if limitations:
        md_lines.append("")
        md_lines.append("## Sınırlamalar")
        for lim in limitations:
            md_lines.append(f"- {lim}")
    if blocking:
        md_lines.append("")
        md_lines.append("## Engelleyici Nedenler (HOLD)")
        for reason in blocking:
            md_lines.append(f"- {reason}")

    return EvidenceReport(
        report_id=report_id,
        release_decision=decision,
        git_dirty=git_dirty or any(dirty_map.get(r.run_id, False) for r in runs),
        ci_gates_passed=ci_gates_passed,
        licenses_verified=all_licenses_ok,
        table_rows=tuple(rows),
        chart_points=tuple(points),
        artifact_checksums=checksums,
        limitations=tuple(limitations),
        blocking_reasons=tuple(blocking),
        markdown_summary="\n".join(md_lines),
    )


__all__ = [
    "EvidenceArtifactRef",
    "EvidenceChartPoint",
    "EvidenceReport",
    "MetricTableRow",
    "ReleaseEvidenceDecision",
    "build_v2_evidence_report",
]
