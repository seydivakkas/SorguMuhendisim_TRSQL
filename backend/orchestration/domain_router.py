"""Domain-aware runtime router with calibrated fallback and zero dataset-ID leakage (V2/F5.03)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from backend.core.contracts import Contract, Intent


class RoutingTarget(StrEnum):
    KPI_TEMPLATE = "kpi_template"
    HATI_ACCURATE = "hati_accurate"
    XIYAN_FAST = "xiyansql_fast"
    CLARIFY = "clarify"


class RoutingFeatures(Contract):
    """Runtime routing features (strictly forbids benchmark/gold dataset identifiers)."""

    intent: Intent
    domain: str = "general"
    has_approved_kpi_template: bool = False
    table_count: int = Field(default=1, ge=0)
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    schema_names: tuple[str, ...] = ()


class RoutingEvidence(Contract):
    """Auditable domain-routing decision and supporting reasons."""

    target: RoutingTarget
    profile_id: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    fallback_used: bool = False
    reasons: tuple[str, ...] = ()


class DomainAwareRouter:
    """Routes queries across approved KPI templates, Hati enterprise, and XiYan fast profiles."""

    def __init__(
        self,
        *,
        min_confidence: float = 0.45,
        min_template_confidence: float = 0.70,
        enterprise_domains: frozenset[str] = frozenset({"enterprise", "finance", "analytics", "erp"}),
    ) -> None:
        self._min_confidence = min_confidence
        self._min_template_confidence = min_template_confidence
        self._enterprise_domains = enterprise_domains

    def route(self, features: RoutingFeatures) -> RoutingEvidence:
        reasons: list[str] = []
        domain_norm = features.domain.strip().lower()

        if features.has_approved_kpi_template and features.confidence_score >= self._min_template_confidence:
            reasons.append("onaylı KPI şablonu eşleşti")
            return RoutingEvidence(
                target=RoutingTarget.KPI_TEMPLATE,
                profile_id=None,
                confidence=features.confidence_score,
                fallback_used=False,
                reasons=tuple(reasons),
            )

        if features.confidence_score < self._min_confidence:
            reasons.append("düşük yönlendirme güveni; güvenli doğruluk yedeğine düşüldü")
            return RoutingEvidence(
                target=RoutingTarget.HATI_ACCURATE,
                profile_id="hati-enterprise",
                confidence=features.confidence_score,
                fallback_used=True,
                reasons=tuple(reasons),
            )

        if (
            domain_norm in self._enterprise_domains
            or features.table_count >= 3
            or features.intent in (Intent.COMPARISON, Intent.TREND)
        ):
            reasons.append(f"kurumsal/karmaşık sorgu ({domain_norm}, tablo={features.table_count})")
            return RoutingEvidence(
                target=RoutingTarget.HATI_ACCURATE,
                profile_id="hati-enterprise",
                confidence=features.confidence_score,
                fallback_used=False,
                reasons=tuple(reasons),
            )

        reasons.append("düşük karmaşıklıklı hızlı profil")
        return RoutingEvidence(
            target=RoutingTarget.XIYAN_FAST,
            profile_id="xiyansql-fast",
            confidence=features.confidence_score,
            fallback_used=False,
            reasons=tuple(reasons),
        )


__all__ = ["DomainAwareRouter", "RoutingEvidence", "RoutingFeatures", "RoutingTarget"]
