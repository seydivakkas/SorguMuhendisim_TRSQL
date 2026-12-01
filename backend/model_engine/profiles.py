"""Manifest-backed model profile registry (V2/F5.01, ADR-0012, ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from backend.core import (
    AssetEntry,
    AssetKind,
    AssetManifest,
    AssetUsage,
    ConfigError,
    ProfileKind,
    RuntimeProfile,
    load_asset_manifest,
    load_runtime_profiles,
    validate_asset_usage,
    verify_asset_file,
)


class ModelProfileRegistry:
    """Registry binding ADR-compliant ``RuntimeProfile``s to verified ``AssetManifest`` entries."""

    def __init__(
        self,
        profiles: Mapping[str, RuntimeProfile],
        asset_manifest: AssetManifest,
    ) -> None:
        self._profiles = dict(profiles)
        self._manifest = asset_manifest

    @classmethod
    def from_paths(
        cls,
        profiles_dir: str | Path,
        model_manifest_path: str | Path,
    ) -> ModelProfileRegistry:
        """Load runtime profiles and the pinned model manifest from disk."""
        profiles = load_runtime_profiles(profiles_dir)
        manifest = load_asset_manifest(model_manifest_path)
        return cls(profiles=profiles, asset_manifest=manifest)

    def profile_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._profiles.keys()))

    def get(self, profile_id: str) -> RuntimeProfile:
        profile = self._profiles.get(profile_id)
        if profile is None:
            raise ConfigError(f"Model profili bulunamadı: {profile_id}")
        return profile

    def activate(
        self,
        profile_id: str,
        *,
        weights_root: str | Path | None = None,
        verify_file: bool = False,
    ) -> tuple[RuntimeProfile, AssetEntry]:
        """Verify manifest backing, license, hash, and optional weight file before activation."""
        profile = self.get(profile_id)
        asset = self._manifest.get(profile.model_key)

        if asset.kind is not AssetKind.MODEL:
            raise ConfigError(
                f"Profil '{profile_id}' için '{profile.model_key}' varlığı model türünde değil."
            )
        if not asset.license.strip():
            raise ConfigError(f"Model '{asset.asset_id}' için lisans bilgisi eksik.")
        if profile.kind is ProfileKind.PRODUCTION and not asset.commercial_allowed:
            raise ConfigError(
                f"Üretim profili '{profile_id}' ticari izni olmayan modelle ({asset.asset_id}) "
                "etkinleştirilemez."
            )
        validate_asset_usage(asset, AssetUsage.INFERENCE)

        if profile.quantization.lower() not in asset.local_path.lower():
            raise ConfigError(
                f"Profil '{profile_id}' nicemleme ({profile.quantization}) ile manifest yolu "
                f"({asset.local_path}) uyuşmuyor."
            )

        if verify_file:
            if weights_root is None:
                raise ConfigError("Ağırlık dosyası doğrulaması için weights_root belirtilmelidir.")
            verify_asset_file(asset, weights_root)

        return profile, asset


__all__ = ["ModelProfileRegistry"]
