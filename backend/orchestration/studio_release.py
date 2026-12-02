"""Fail-closed release readiness gate & safe tag rollback service (Feature #7 / F11.16)."""

from __future__ import annotations

import re
import threading
from datetime import UTC, datetime
from uuid import uuid4

from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    OfflineAssetManifestDTO,
    ReleaseActionResponseDTO,
    SettingsViewDTO,
)

_RELEASE_APPROVER_ROLES = frozenset({"admin", "release_owner", "owner"})
_SAFE_TAG_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class ReleaseGateConflictError(ConfigError):
    """Raised when release readiness gates or rollback tag allowlist checks fail."""


def _evaluate_gates(manifest: OfflineAssetManifestDTO) -> tuple[str, ...]:
    reasons: list[str] = []
    if not manifest.offline_env_enforced:
        reasons.append("Çevrimdışı çalışma modu zorunlu değil.")
    if not manifest.wheels_present:
        reasons.append("Yerel Python wheel paketleri doğrulanmadı.")
    if not manifest.models_verified:
        reasons.append("Yerel model ağırlıkları ve SHA-256 özeti doğrulanmadı.")
    if manifest.external_network_calls > 0:
        reasons.append("Dış ağ çağrısı sayısı sıfır olmalıdır.")
    if not manifest.security_gate_passed:
        reasons.append("Güvenlik kapısı (G4) geçilmedi.")
    if manifest.scenarios_total < 30 or manifest.scenarios_passed != manifest.scenarios_total:
        reasons.append("En az 30 kabul senaryosunun tamamı geçmiş olmalıdır.")
    if not manifest.rollback_tag.strip() or not _SAFE_TAG_RE.match(manifest.rollback_tag.strip()):
        reasons.append("Geçerli bir geri alma etiketi (rollback_tag) tanımlı değil.")
    return tuple(reasons)


class ReleaseGateService:
    """Server-authoritative release checklist, gate approval, and allowlisted rollback."""

    def __init__(
        self,
        *,
        manifest: OfflineAssetManifestDTO | None = None,
        release_id: str = "rel-v2-0-0",
        version: str = "2.0.0",
        safe_rollback_tags: frozenset[str] | None = None,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._manifest = manifest or OfflineAssetManifestDTO(
            wheels_present=True,
            models_verified=True,
            offline_env_enforced=True,
            external_network_calls=0,
            security_gate_passed=True,
            scenarios_passed=32,
            scenarios_total=32,
            rollback_tag="v2.0.0-safe",
        )
        self._release_id = release_id
        self._version = version
        self._safe_tags = safe_rollback_tags or frozenset(
            {self._manifest.rollback_tag, "v2.0.0-safe", "v1.9.0-stable"}
        )
        self._audit = audit_sink
        self._lock = threading.Lock()
        self._approved_for_release = False
        self._active_tag = self._manifest.rollback_tag
        self._high_contrast = False

    def get_settings(self, auth: AuthContext) -> SettingsViewDTO:
        del auth
        reasons = _evaluate_gates(self._manifest)
        with self._lock:
            return SettingsViewDTO(
                release_id=self._release_id,
                version=self._version,
                offline_mode_enforced=self._manifest.offline_env_enforced,
                wheels_verified=self._manifest.wheels_present,
                models_verified=self._manifest.models_verified,
                external_network_calls=self._manifest.external_network_calls,
                security_gate_passed=self._manifest.security_gate_passed,
                scenarios_passed=self._manifest.scenarios_passed,
                scenarios_total=self._manifest.scenarios_total,
                rollback_tag=self._active_tag,
                high_contrast_enabled=self._high_contrast,
                approved_for_release=self._approved_for_release and not reasons,
                blocking_reasons=reasons,
            )

    def approve_release(
        self,
        auth: AuthContext,
        *,
        release_id: str | None = None,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> ReleaseActionResponseDTO:
        """Fail closed unless caller is release_owner/admin and every gate passes."""
        del reason
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _RELEASE_APPROVER_ROLES):
            raise AuthorizationError("Sürüm onayı için yönetici veya sürüm sahibi rolü gereklidir.")

        target_id = (release_id or self._release_id).strip()
        if target_id != self._release_id or "dirty" in target_id.lower():
            raise ReleaseGateConflictError(f"Sürüm adayı doğrulama kapısından geçemedi: {target_id}")

        blocking = _evaluate_gates(self._manifest)
        if blocking:
            raise ReleaseGateConflictError(f"Sürüm kapıları sağlanmadı: {' '.join(blocking)}")

        ts = now or datetime.now(UTC)
        with self._lock:
            self._approved_for_release = True
            active_tag = self._active_tag

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="release_gate",
                    status="approved",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"release_id": target_id, "active_tag": active_tag},
                )
            )
        return ReleaseActionResponseDTO(
            release_id=target_id,
            status="approved",
            active_tag=active_tag,
            updated_at=ts,
        )

    def rollback_release(
        self,
        auth: AuthContext,
        *,
        rollback_tag: str | None = None,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> ReleaseActionResponseDTO:
        """Roll back only to a validated allowlisted safe release tag (never unsafe legacy)."""
        del reason
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _RELEASE_APPROVER_ROLES):
            raise AuthorizationError("Geri alma işlemi için yönetici veya sürüm sahibi rolü gereklidir.")

        tag = (rollback_tag or "").strip()
        if not tag or not _SAFE_TAG_RE.match(tag):
            raise ValueError("Geçersiz geri alma etiketi biçimi.")
        if tag not in self._safe_tags or "unsafe" in tag.lower():
            raise ReleaseGateConflictError(
                f"Güvensiz veya kayıtlı olmayan geri alma etiketi reddedildi: {tag}"
            )

        ts = now or datetime.now(UTC)
        with self._lock:
            self._active_tag = tag
            self._approved_for_release = False

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="release_gate",
                    status="rolled_back",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"release_id": self._release_id, "rollback_tag": tag},
                )
            )
        return ReleaseActionResponseDTO(
            release_id=self._release_id,
            status="rolled_back",
            active_tag=tag,
            updated_at=ts,
        )


__all__ = ["ReleaseGateConflictError", "ReleaseGateService"]
