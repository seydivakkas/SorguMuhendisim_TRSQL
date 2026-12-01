"""Versioned, approval-gated enterprise metric registry (V2/F4.01)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field, model_validator

from backend.core.contracts import Contract, MetricDefinition
from backend.core.errors import ConfigError


class ApprovalStatus(StrEnum):
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    RETIRED = "retired"


def compute_metric_source_hash(
    *,
    tenant_id: str,
    metric_id: str,
    version: int,
    formula: str,
    base_table: str,
    grain: tuple[str, ...],
    unit: str,
    filters: tuple[str, ...],
) -> str:
    """Compute canonical SHA-256 provenance digest for a metric version."""
    payload = {
        "tenant_id": tenant_id,
        "metric_id": metric_id,
        "version": version,
        "formula": formula,
        "base_table": base_table,
        "grain": list(grain),
        "unit": unit,
        "filters": list(filters),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class MetricVersion(Contract):
    """Immutable, versioned metric definition with effective interval and approval state."""

    tenant_id: str = Field(min_length=1)
    metric_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    name: str = Field(min_length=1)
    formula: str = Field(min_length=1)
    base_table: str = Field(min_length=1)
    grain: tuple[str, ...] = Field(min_length=1)
    unit: str = Field(min_length=1)
    filters: tuple[str, ...] = ()
    synonyms: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    effective_from: datetime
    effective_to: datetime | None = None
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT
    source_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _validate_interval(self) -> MetricVersion:
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to tarihi effective_from tarihinden büyük olmalıdır.")
        return self

    @property
    def is_approved(self) -> bool:
        return self.approval_status is ApprovalStatus.APPROVED

    def is_effective_at(self, moment: datetime) -> bool:
        return self.effective_from <= moment and (self.effective_to is None or moment < self.effective_to)

    def to_v1_metric(self) -> MetricDefinition:
        """Adapt an approved ``MetricVersion`` to a v1 :class:`MetricDefinition`."""
        if not self.is_approved:
            raise ConfigError(
                f"Onaysız metrik sürümü ({self.metric_id}@{self.version}) v1 sözleşmesine aktarılamaz."
            )
        return MetricDefinition(
            metric_id=self.metric_id,
            name=self.name,
            expression=self.formula,
            base_table=self.base_table,
            filters=self.filters,
            version=self.version,
            synonyms=self.synonyms,
        )


def _intervals_overlap(a: MetricVersion, b: MetricVersion) -> bool:
    a_end = a.effective_to
    b_end = b.effective_to
    if a_end is not None and a_end <= b.effective_from:
        return False
    return not (b_end is not None and b_end <= a.effective_from)


class MetricRegistry:
    """In-memory registry of immutable ``MetricVersion`` objects with v1 adapter support."""

    def __init__(self, versions: Sequence[MetricVersion] = ()) -> None:
        self._by_key: dict[tuple[str, str, int], MetricVersion] = {}
        self._by_metric: dict[tuple[str, str], list[MetricVersion]] = {}
        for entry in versions:
            self.register(entry)

    def register(self, entry: MetricVersion) -> None:
        key = (entry.tenant_id, entry.metric_id, entry.version)
        if key in self._by_key:
            raise ConfigError(
                f"Metrik sürümü zaten kayıtlı: {entry.tenant_id}/{entry.metric_id}@{entry.version}"
            )
        metric_key = (entry.tenant_id, entry.metric_id)
        existing = self._by_metric.setdefault(metric_key, [])
        if entry.is_approved:
            for other in existing:
                if other.is_approved and _intervals_overlap(entry, other):
                    raise ConfigError(
                        f"Onaylı metrik sürümleri çakışıyor: {entry.metric_id} "
                        f"(v{other.version} ve v{entry.version})."
                    )
        self._by_key[key] = entry
        existing.append(entry)

    def get(self, tenant_id: str, metric_id: str, *, version: int) -> MetricVersion:
        """Retrieve a specific immutable metric version."""
        entry = self._by_key.get((tenant_id, metric_id, version))
        if entry is None:
            raise ConfigError(f"Metrik sürümü bulunamadı: {tenant_id}/{metric_id}@{version}")
        return entry

    def versions_for(self, tenant_id: str, metric_id: str) -> tuple[MetricVersion, ...]:
        """Return all registered versions of ``metric_id`` ordered by version number."""
        entries = self._by_metric.get((tenant_id, metric_id), [])
        return tuple(sorted(entries, key=lambda m: m.version))

    def resolve_active(
        self,
        tenant_id: str,
        metric_id: str,
        *,
        as_of: datetime,
    ) -> MetricVersion:
        """Resolve the single approved metric version active at ``as_of``."""
        matches = [
            m
            for m in self._by_metric.get((tenant_id, metric_id), [])
            if m.is_approved and m.is_effective_at(as_of)
        ]
        if not matches:
            raise ConfigError(f"Belirtilen tarih için onaylı metrik bulunamadı: {tenant_id}/{metric_id}")
        if len(matches) > 1:
            raise ConfigError(
                f"Belirtilen tarih için çakışan birden fazla onaylı metrik var: {tenant_id}/{metric_id}"
            )
        return matches[0]

    def approved_for_prompt(self, tenant_id: str, *, as_of: datetime) -> tuple[MetricVersion, ...]:
        """Return only approved metrics effective at ``as_of``; unapproved drafts are excluded."""
        out: list[MetricVersion] = []
        for (tid, _mid), versions in sorted(self._by_metric.items()):
            if tid != tenant_id:
                continue
            for entry in versions:
                if entry.is_approved and entry.is_effective_at(as_of):
                    out.append(entry)
        return tuple(sorted(out, key=lambda m: (m.metric_id, m.version)))

    @classmethod
    def from_v1_metrics(
        cls,
        metrics: Sequence[MetricDefinition],
        *,
        tenant_id: str = "default",
        effective_from: datetime | None = None,
        grain: tuple[str, ...] = ("row",),
        unit: str = "scalar",
        approval_status: ApprovalStatus = ApprovalStatus.APPROVED,
    ) -> MetricRegistry:
        """Adapt v1 :class:`MetricDefinition` objects into a :class:`MetricRegistry`."""
        start = effective_from or datetime(2026, 1, 1, tzinfo=UTC)
        converted: list[MetricVersion] = []
        for m in metrics:
            digest = compute_metric_source_hash(
                tenant_id=tenant_id,
                metric_id=m.metric_id,
                version=m.version,
                formula=m.expression,
                base_table=m.base_table,
                grain=grain,
                unit=unit,
                filters=m.filters,
            )
            converted.append(
                MetricVersion(
                    tenant_id=tenant_id,
                    metric_id=m.metric_id,
                    version=m.version,
                    name=m.name,
                    formula=m.expression,
                    base_table=m.base_table,
                    grain=grain,
                    unit=unit,
                    filters=m.filters,
                    synonyms=m.synonyms,
                    effective_from=start,
                    approval_status=approval_status,
                    source_hash=digest,
                )
            )
        return cls(converted)


__all__ = [
    "ApprovalStatus",
    "MetricRegistry",
    "MetricVersion",
    "compute_metric_source_hash",
]
