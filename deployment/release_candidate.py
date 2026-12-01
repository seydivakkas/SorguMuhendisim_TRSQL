"""Offline ReleaseCandidate verifier for wheel/model assets, zero external calls, & rollback (V2/F11.16)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pydantic import Field

from backend.core import Contract
from deployment.verify_models import compute_sha256


class OfflineAssetManifest(Contract):
    """Inventory of local offline installation assets, E2E checks, and network/security posture."""

    wheels_present: bool
    models_verified: bool
    offline_env_enforced: bool = True
    external_network_calls: int = Field(default=0, ge=0)
    security_gate_passed: bool
    scenarios_passed: int = Field(ge=0)
    scenarios_total: int = Field(ge=0)
    rollback_tag: str = Field(min_length=1)


class ReleaseCandidate(Contract):
    """Fail-closed release gate decision blocking unverified, network-dependent, or unsafe builds."""

    release_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    offline_ready: bool
    security_ready: bool
    rollback_ready: bool
    scenarios_complete: bool
    approved_for_release: bool
    blocking_reasons: tuple[str, ...] = ()


def verify_local_asset_checksums(
    assets_dir: Path,
    expected_sha256: Mapping[str, str],
) -> tuple[bool, tuple[str, ...]]:
    """Verify every required local wheel/asset SHA-256 without network access."""
    if not expected_sha256:
        return False, ("Beklenen yerel varlık manifestosu boş.",)
    errors: list[str] = []
    for filename, expected_hash in sorted(expected_sha256.items()):
        path = assets_dir / filename
        if not path.is_file():
            errors.append(f"Eksik çevrimdışı varlık: {filename}")
            continue
        actual = compute_sha256(path)
        if actual.lower() != expected_hash.strip().lower():
            errors.append(f"SHA-256 uyuşmazlığı: {filename}")
    return (not errors), tuple(errors)


def evaluate_release_candidate(
    *,
    release_id: str,
    version: str,
    assets: OfflineAssetManifest,
    required_scenarios: int = 30,
) -> ReleaseCandidate:
    """Approve release only if offline assets, zero network calls, security gates, & >=30 E2E pass."""
    if required_scenarios < 1:
        raise ValueError("required_scenarios pozitif olmalıdır.")

    reasons: list[str] = []
    if not assets.wheels_present:
        reasons.append("Yerel wheelhouse paketi eksik.")
    if not assets.models_verified:
        reasons.append("Yerel model ağırlık SHA-256 doğrulaması eksik.")
    if not assets.offline_env_enforced:
        reasons.append("Çevrimdışı ortam bayrakları zorunlu değil.")
    if assets.external_network_calls > 0:
        reasons.append(f"Dış ağ çağrısı tespit edildi ({assets.external_network_calls} adet); yasaktır.")
    if not assets.security_gate_passed:
        reasons.append("Güvenlik regresyon kapısı (G4/G7) başarısız.")
    if assets.scenarios_total < required_scenarios:
        reasons.append(
            f"Sentetik + eski senaryo kapsamı yetersiz ({assets.scenarios_total} < {required_scenarios})."
        )
    elif assets.scenarios_passed < assets.scenarios_total:
        reasons.append(f"Tüm senaryolar geçmedi ({assets.scenarios_passed}/{assets.scenarios_total}).")
    if not assets.rollback_tag.strip():
        reasons.append("Geri dönüş (rollback) etiketi tanımsız.")

    offline_ready = (
        assets.wheels_present
        and assets.models_verified
        and assets.offline_env_enforced
        and assets.external_network_calls == 0
    )
    security_ready = assets.security_gate_passed
    rollback_ready = bool(assets.rollback_tag.strip())
    scenarios_complete = (
        assets.scenarios_total >= required_scenarios and assets.scenarios_passed == assets.scenarios_total
    )

    return ReleaseCandidate(
        release_id=release_id,
        version=version,
        offline_ready=offline_ready,
        security_ready=security_ready,
        rollback_ready=rollback_ready,
        scenarios_complete=scenarios_complete,
        approved_for_release=(not reasons),
        blocking_reasons=tuple(reasons),
    )


__all__ = [
    "OfflineAssetManifest",
    "ReleaseCandidate",
    "evaluate_release_candidate",
    "verify_local_asset_checksums",
]
