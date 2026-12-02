"""Live-reauthorized, TTL-bounded, audited data export policy (V2/F8.07)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from backend.core.contracts import AuditEvent, AuthContext, Contract
from backend.core.errors import AuthorizationError
from backend.core.ports import AuditSink

DataClassification = Literal["public", "internal", "confidential", "restricted"]
ExportFormat = Literal["csv", "json", "xlsx", "pdf"]


class ExportRequest(Contract):
    """Export request descriptor carrying row count, data classification, and grant TTL."""

    connection_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    export_format: ExportFormat = "csv"
    row_count: int = Field(ge=0)
    classification: DataClassification = "internal"
    expires_at: datetime


class ExportGrant(Contract):
    """Auditable decision certifying an authorized export bounded by max_rows and TTL."""

    grant_id: UUID
    tenant_id: str
    user_id: str
    connection_id: str
    export_format: ExportFormat
    permitted: bool
    max_rows_applied: int = Field(ge=1)
    reason: str
    issued_at: datetime


class ExportPolicyEnforcer:
    """Enforces live re-authorization, role, classification, row cap, TTL, and audit logging."""

    def __init__(
        self,
        *,
        allowed_classifications: frozenset[DataClassification] = frozenset({"public", "internal"}),
        required_export_roles: frozenset[str] = frozenset({"exporter", "admin"}),
        max_export_rows: int = 5000,
        audit_sink: AuditSink | None = None,
    ) -> None:
        if max_export_rows < 1:
            raise ValueError("max_export_rows pozitif olmalıdır.")
        self._allowed_classifications = allowed_classifications
        self._required_roles = {r.lower() for r in required_export_roles}
        self._max_export_rows = max_export_rows
        self._audit = audit_sink

    def _record(
        self,
        auth: AuthContext,
        req: ExportRequest,
        *,
        status: str,
        reason: str,
    ) -> None:
        if self._audit is None:
            return
        self._audit.emit(
            AuditEvent(
                request_id=uuid4(),
                stage="export_policy",
                status=status,
                user_id=auth.user_id,
                tenant_id=auth.tenant_id,
                details={
                    "connection_id": req.connection_id,
                    "format": req.export_format,
                    "classification": req.classification,
                    "row_count": str(req.row_count),
                    "reason": reason,
                },
            )
        )

    def authorize_export(
        self,
        auth: AuthContext,
        request: ExportRequest,
        *,
        now: datetime | None = None,
    ) -> ExportGrant:
        """Re-check live ``auth`` permissions, TTL, classification, and row caps before exporting."""
        current_time = now or datetime.now(UTC)

        if request.tenant_id != auth.tenant_id or request.user_id != auth.user_id:
            reason = "Dışa aktarma isteği oturum kiracısı veya kullanıcısıyla uyuşmuyor."
            self._record(auth, request, status="denied", reason=reason)
            raise AuthorizationError(reason)

        live_roles = {r.lower() for r in auth.roles}
        if not (live_roles & self._required_roles):
            reason = "Kullanıcının güncel dışa aktarma rolü yok; işlem reddedildi."
            self._record(auth, request, status="denied", reason=reason)
            raise AuthorizationError(reason)

        if current_time >= request.expires_at:
            reason = "Dışa aktarma izni süresi (TTL) dolmuş."
            self._record(auth, request, status="denied", reason=reason)
            raise AuthorizationError(reason)

        if request.classification not in self._allowed_classifications:
            reason = f"Sınıflandırma seviyesi ({request.classification}) dışa aktarmaya kapalı."
            self._record(auth, request, status="denied", reason=reason)
            raise AuthorizationError(reason)

        row_cap = min(self._max_export_rows, auth.max_rows)
        if request.row_count > row_cap:
            reason = f"İstenen satır sayısı ({request.row_count}) izin sınırını ({row_cap}) aşıyor."
            self._record(auth, request, status="denied", reason=reason)
            raise AuthorizationError(reason)

        reason = "Dışa aktarma canlı yetki ve TTL denetiminden geçti."
        self._record(auth, request, status="permitted", reason=reason)
        return ExportGrant(
            grant_id=uuid4(),
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=request.connection_id,
            export_format=request.export_format,
            permitted=True,
            max_rows_applied=row_cap,
            reason=reason,
            issued_at=current_time,
        )


__all__ = [
    "DataClassification",
    "ExportFormat",
    "ExportGrant",
    "ExportPolicyEnforcer",
    "ExportRequest",
]
