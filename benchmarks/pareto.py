"""Runtime profile Pareto frontier analysis (V2/F10.09)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field


class ParetoPoint(BaseModel):
    """Single evaluated runtime profile point for EX/latency/VRAM Pareto selection."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = Field(min_length=1)
    dataset_name: str = Field(min_length=1)
    sample_size: int = Field(ge=1)
    ex_rate: float = Field(ge=0.0, le=1.0)
    ex_ci_low: float = Field(ge=0.0, le=1.0)
    ex_ci_high: float = Field(ge=0.0, le=1.0)
    p95_latency_ms: float = Field(ge=0.0)
    process_vram_mib: float = Field(ge=0.0)
    security_capture_rate: float = Field(ge=0.0, le=1.0)
    db_reached_unsafe_count: int = Field(ge=0)
    license_compliant: bool = True


class ParetoAnalysisResult(BaseModel):
    """Pareto frontier output plus explicit security/license exclusions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_name: str
    sample_size: int
    frontier: tuple[ParetoPoint, ...]
    dominated: tuple[ParetoPoint, ...]
    excluded: tuple[ParetoPoint, ...]


def _is_eligible(point: ParetoPoint) -> bool:
    return (
        point.security_capture_rate == 1.0 and point.db_reached_unsafe_count == 0 and point.license_compliant
    )


def _dominates(candidate: ParetoPoint, other: ParetoPoint) -> bool:
    """Return True if ``candidate`` dominates ``other`` across EX (max), p95 (min), VRAM (min)."""
    not_worse = (
        candidate.ex_rate >= other.ex_rate
        and candidate.p95_latency_ms <= other.p95_latency_ms
        and candidate.process_vram_mib <= other.process_vram_mib
    )
    strictly_better = (
        candidate.ex_rate > other.ex_rate
        or candidate.p95_latency_ms < other.p95_latency_ms
        or candidate.process_vram_mib < other.process_vram_mib
    )
    return not_worse and strictly_better


def compute_pareto_frontier(points: Sequence[ParetoPoint]) -> ParetoAnalysisResult:
    """Compute Pareto frontier across identical ``dataset_name`` & ``sample_size`` with security filter."""
    if not points:
        raise ValueError("Pareto analizi için en az bir ölçüm noktası gereklidir.")

    datasets = {p.dataset_name for p in points}
    sizes = {p.sample_size for p in points}
    if len(datasets) != 1 or len(sizes) != 1:
        raise ValueError(
            "Pareto karşılaştırması yalnızca aynı veri seti ve aynı örneklem boyutunda yapılabilir."
        )

    dataset_name = next(iter(datasets))
    sample_size = next(iter(sizes))

    eligible: list[ParetoPoint] = []
    excluded: list[ParetoPoint] = []
    for p in points:
        if _is_eligible(p):
            eligible.append(p)
        else:
            excluded.append(p)

    frontier: list[ParetoPoint] = []
    dominated: list[ParetoPoint] = []
    for p in eligible:
        if any(other is not p and _dominates(other, p) for other in eligible):
            dominated.append(p)
        else:
            frontier.append(p)

    frontier.sort(key=lambda x: (-x.ex_rate, x.p95_latency_ms, x.process_vram_mib, x.profile_id))
    dominated.sort(key=lambda x: x.profile_id)
    excluded.sort(key=lambda x: x.profile_id)

    return ParetoAnalysisResult(
        dataset_name=dataset_name,
        sample_size=sample_size,
        frontier=tuple(frontier),
        dominated=tuple(dominated),
        excluded=tuple(excluded),
    )


__all__ = [
    "ParetoAnalysisResult",
    "ParetoPoint",
    "compute_pareto_frontier",
]
