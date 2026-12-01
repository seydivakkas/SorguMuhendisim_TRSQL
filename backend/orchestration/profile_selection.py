"""SLA- and hardware-aware runtime profile selection (V2/F5.02)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import StrEnum

from pydantic import Field

from backend.core import ConfigError, Contract, ProfileKind, RuntimeProfile

_DEFAULT_MODEL_VRAM_ESTIMATES_MIB: dict[str, int] = {
    "hati-glint-sql-9b": 6400,
    "xiyansql-qwencoder-7b": 6100,
    "arctic-text2sql-r1-7b": 6100,
    "qwen3-4b-instruct": 3600,
}


class SlaTier(StrEnum):
    FAST = "fast"
    ACCURATE = "accurate"


class ProfileChoiceRequest(Contract):
    """Input criteria for selecting a hardware-compatible runtime profile."""

    sla_tier: SlaTier = SlaTier.FAST
    available_vram_mib: int = Field(gt=0)
    allow_research: bool = False
    requested_profile_id: str | None = None


class ProfileDecision(Contract):
    """Auditable runtime profile selection outcome."""

    selected_profile: RuntimeProfile
    reason: str
    rejected_profiles: dict[str, str] = Field(default_factory=dict)


def select_runtime_profile(
    profiles: Sequence[RuntimeProfile],
    request: ProfileChoiceRequest,
    *,
    model_vram_estimates_mib: Mapping[str, int] | None = None,
) -> ProfileDecision:
    """Filter profiles by research permission and VRAM fit, then pick by SLA tier."""
    if not profiles:
        raise ConfigError("Seçilebilir çalışma profili bulunamadı.")

    estimates = dict(_DEFAULT_MODEL_VRAM_ESTIMATES_MIB)
    if model_vram_estimates_mib:
        estimates.update(model_vram_estimates_mib)

    eligible: list[tuple[RuntimeProfile, int]] = []
    rejected: dict[str, str] = {}

    for prof in profiles:
        if prof.kind is ProfileKind.RESEARCH and not request.allow_research:
            rejected[prof.profile_id] = "araştırma profili üretim SLA seçimine kapalı"
            continue
        required_vram = estimates.get(prof.model_key, prof.vram_budget_mib)
        if required_vram > request.available_vram_mib or required_vram > prof.vram_budget_mib:
            rejected[prof.profile_id] = (
                f"yetersiz VRAM ({required_vram} MiB > {request.available_vram_mib} MiB)"
            )
            continue
        eligible.append((prof, required_vram))

    if request.requested_profile_id is not None:
        match = next(
            ((p, v) for p, v in eligible if p.profile_id == request.requested_profile_id),
            None,
        )
        if match is None:
            reason = rejected.get(request.requested_profile_id, "profil bulunamadı")
            raise ConfigError(f"İstenen profil '{request.requested_profile_id}' seçilemedi: {reason}")
        return ProfileDecision(
            selected_profile=match[0],
            reason=f"kullanıcı izinli profil seçimi ({match[0].profile_id})",
            rejected_profiles=rejected,
        )

    if not eligible:
        raise ConfigError(f"Mevcut VRAM ({request.available_vram_mib} MiB) ile uyumlu profil bulunamadı.")

    if request.sla_tier is SlaTier.FAST:
        chosen, _ = min(
            eligible,
            key=lambda item: (
                0 if "fast" in item[0].profile_id else 1,
                item[0].thinking_threshold,
                item[1],
                item[0].profile_id,
            ),
        )
        reason = f"hızlı SLA profili seçildi ({chosen.profile_id})"
    else:
        chosen, _ = max(
            eligible,
            key=lambda item: (
                1 if "enterprise" in item[0].profile_id else 0,
                item[0].thinking_threshold,
                item[1],
                item[0].profile_id,
            ),
        )
        reason = f"yüksek doğruluk SLA profili seçildi ({chosen.profile_id})"

    return ProfileDecision(
        selected_profile=chosen,
        reason=reason,
        rejected_profiles=rejected,
    )


__all__ = [
    "ProfileChoiceRequest",
    "ProfileDecision",
    "SlaTier",
    "select_runtime_profile",
]
