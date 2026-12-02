"""Governance approval workflow API for rules, metrics, and glossary terms (V2/F4.09)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from backend.api.rate_limit import RateLimiter
from backend.core.contracts import AuditEvent, AuthContext, Contract
from backend.core.errors import AuthorizationError, ConfigError
from backend.core.ports import AuditSink

ArtifactKind = Literal["rule", "metric", "glossary"]
ApprovalStatus = Literal["draft", "review", "approved", "retired"]

_APPROVER_ROLES = frozenset({"admin", "approver", "steward"})
_AUTHORING_ROLES = frozenset({"analyst", "steward", "approver", "operator", "admin"})


class AuthProvider(Protocol):
    """Protocol for authenticating bearer tokens into :class:`AuthContext`."""

    def authenticate(self, token: str | None) -> AuthContext: ...


class GovernanceConflictError(ConfigError):
    """Raised on stale revision or invalid approval workflow state transition."""


class ApprovalRecord(Contract):
    """Immutable audit-tracked lifecycle record for an enterprise governance artifact."""

    record_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    artifact_kind: ArtifactKind
    artifact_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    status: ApprovalStatus
    author_id: str = Field(min_length=1)
    reviewer_id: str | None = None
    revision: int = Field(default=1, ge=1)
    updated_by: str = Field(min_length=1)
    updated_at: datetime


class DraftCreateBody(BaseModel):
    """Request body for registering a governance artifact draft."""

    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(min_length=1)
    artifact_kind: ArtifactKind
    artifact_id: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)


class TransitionBody(BaseModel):
    """Optimistic-revision transition payload."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)


class ApprovalWorkflowService:
    """Draft -> review -> approved -> retired state machine with separation of duties."""

    def __init__(self, *, audit_sink: AuditSink | None = None) -> None:
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str], ApprovalRecord] = {}
        self._audit = audit_sink

    def _emit_audit(self, auth: AuthContext, record: ApprovalRecord, action: str) -> None:
        if self._audit is None:
            return
        self._audit.emit(
            AuditEvent(
                request_id=uuid4(),
                stage="governance_workflow",
                status=f"{action}:{record.status}",
                user_id=auth.user_id,
                tenant_id=auth.tenant_id,
                details={
                    "record_id": record.record_id,
                    "artifact_kind": record.artifact_kind,
                    "artifact_id": record.artifact_id,
                    "revision": str(record.revision),
                },
            )
        )

    def _get_for_tenant(self, tenant_id: str, record_id: str) -> ApprovalRecord:
        rec = self._records.get((tenant_id, record_id))
        if rec is None:
            raise AuthorizationError(f"Onay kaydı bulunamadı veya yetkisiz: {record_id}")
        return rec

    def _require_author(self, auth: AuthContext) -> None:
        caller_roles = {r.lower() for r in auth.roles}
        if not (caller_roles & _AUTHORING_ROLES):
            raise AuthorizationError("Taslak oluşturmak için yetkili rol gereklidir.")

    def _require_approver(self, auth: AuthContext) -> None:
        caller_roles = {r.lower() for r in auth.roles}
        if not (caller_roles & _APPROVER_ROLES):
            raise AuthorizationError("Onay veya emekliye ayırma için yetkili yönetici rolü gereklidir.")

    def list_records(self, auth: AuthContext) -> tuple[ApprovalRecord, ...]:
        """List all governance approval records owned by ``auth.tenant_id``."""
        with self._lock:
            return tuple(rec for (tid, _rid), rec in sorted(self._records.items()) if tid == auth.tenant_id)

    def create_draft(
        self,
        auth: AuthContext,
        body: DraftCreateBody,
        *,
        now: datetime | None = None,
    ) -> ApprovalRecord:
        """Create a draft governance approval record owned by ``auth.tenant_id``."""
        self._require_author(auth)
        key = (auth.tenant_id, body.record_id)
        with self._lock:
            if key in self._records:
                raise GovernanceConflictError(f"Onay kaydı zaten mevcut: {body.record_id}")
            rec = ApprovalRecord(
                record_id=body.record_id,
                tenant_id=auth.tenant_id,
                artifact_kind=body.artifact_kind,
                artifact_id=body.artifact_id,
                version=body.version,
                status="draft",
                author_id=auth.user_id,
                reviewer_id=None,
                revision=1,
                updated_by=auth.user_id,
                updated_at=now or datetime.now(UTC),
            )
            self._records[key] = rec
        self._emit_audit(auth, rec, "create_draft")
        return rec

    def submit_for_review(
        self,
        auth: AuthContext,
        record_id: str,
        *,
        expected_revision: int,
        now: datetime | None = None,
    ) -> ApprovalRecord:
        """Transition a ``draft`` record to ``review`` with optimistic revision lock."""
        caller_roles = {r.lower() for r in auth.roles}
        with self._lock:
            rec = self._get_for_tenant(auth.tenant_id, record_id)
            if rec.author_id != auth.user_id and not (caller_roles & _APPROVER_ROLES):
                raise AuthorizationError("Başka bir kullanıcının taslağını incelemeye gönderemezsiniz.")
            if rec.revision != expected_revision:
                raise GovernanceConflictError("Sürüm çakışması: kayıt güncel değil.")
            if rec.status != "draft":
                raise GovernanceConflictError("Yalnızca taslak (draft) kayıtlar incelemeye gönderilebilir.")
            updated = rec.model_copy(
                update={
                    "status": "review",
                    "revision": rec.revision + 1,
                    "updated_by": auth.user_id,
                    "updated_at": now or datetime.now(UTC),
                }
            )
            self._records[(auth.tenant_id, record_id)] = updated
        self._emit_audit(auth, updated, "submit")
        return updated

    def approve(
        self,
        auth: AuthContext,
        record_id: str,
        *,
        expected_revision: int,
        now: datetime | None = None,
    ) -> ApprovalRecord:
        """Approve a ``review`` record; blocks self-approval, non-approvers, and stale revisions."""
        self._require_approver(auth)
        with self._lock:
            rec = self._get_for_tenant(auth.tenant_id, record_id)
            if rec.author_id == auth.user_id:
                raise AuthorizationError("Kendi oluşturduğunuz kaydı onaylayamazsınız (görev ayrılığı).")
            if rec.revision != expected_revision:
                raise GovernanceConflictError("Sürüm çakışması: onay için beklenen revizyon güncel değil.")
            if rec.status != "review":
                raise GovernanceConflictError("Yalnızca incelemede (review) olan kayıtlar onaylanabilir.")
            updated = rec.model_copy(
                update={
                    "status": "approved",
                    "reviewer_id": auth.user_id,
                    "revision": rec.revision + 1,
                    "updated_by": auth.user_id,
                    "updated_at": now or datetime.now(UTC),
                }
            )
            self._records[(auth.tenant_id, record_id)] = updated
        self._emit_audit(auth, updated, "approve")
        return updated

    def retire(
        self,
        auth: AuthContext,
        record_id: str,
        *,
        expected_revision: int,
        now: datetime | None = None,
    ) -> ApprovalRecord:
        """Retire an ``approved`` record with optimistic revision check."""
        self._require_approver(auth)
        with self._lock:
            rec = self._get_for_tenant(auth.tenant_id, record_id)
            if rec.revision != expected_revision:
                raise GovernanceConflictError("Sürüm çakışması: kayıt güncel değil.")
            if rec.status != "approved":
                raise GovernanceConflictError("Yalnızca onaylı (approved) kayıtlar emekliye ayrılabilir.")
            updated = rec.model_copy(
                update={
                    "status": "retired",
                    "revision": rec.revision + 1,
                    "updated_by": auth.user_id,
                    "updated_at": now or datetime.now(UTC),
                }
            )
            self._records[(auth.tenant_id, record_id)] = updated
        self._emit_audit(auth, updated, "retire")
        return updated


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if authorization[:7].lower() == "bearer ":
        return authorization[7:].strip() or None
    return None


def create_governance_router(
    service: ApprovalWorkflowService,
    auth_provider: AuthProvider,
    *,
    auth_failure_limiter: RateLimiter | None = None,
) -> APIRouter:
    """Create FastAPI router exposing tenant-isolated governance approval endpoints."""
    router = APIRouter(prefix="/v1/governance/approvals", tags=["governance"])

    async def current_auth(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> AuthContext:
        client_key = f"auth-fail:{request.client.host if request.client else 'unknown'}"
        if auth_failure_limiter is not None:
            wait = auth_failure_limiter.retry_after(client_key)
            if wait is not None:
                raise HTTPException(
                    status_code=429,
                    detail="Çok fazla başarısız kimlik doğrulama denemesi; lütfen daha sonra tekrar deneyin.",
                    headers={"Retry-After": str(wait)},
                )
        token = _extract_bearer(authorization)
        if token is None:
            if auth_failure_limiter is not None:
                auth_failure_limiter.check(client_key)
            raise HTTPException(status_code=401, detail="Yetkilendirme başlığı eksik.")
        try:
            return auth_provider.authenticate(token)
        except AuthorizationError as exc:
            if auth_failure_limiter is not None:
                auth_failure_limiter.check(client_key)
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @router.get("", response_model=list[ApprovalRecord])
    async def list_route(auth: AuthContext = Depends(current_auth)) -> list[ApprovalRecord]:
        return list(service.list_records(auth))

    @router.post("", response_model=ApprovalRecord, status_code=201)
    async def create_route(
        body: DraftCreateBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ApprovalRecord:
        try:
            return service.create_draft(auth, body)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except GovernanceConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/{record_id}/submit", response_model=ApprovalRecord)
    async def submit_route(
        record_id: str,
        body: TransitionBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ApprovalRecord:
        try:
            return service.submit_for_review(auth, record_id, expected_revision=body.expected_revision)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except GovernanceConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/{record_id}/approve", response_model=ApprovalRecord)
    async def approve_route(
        record_id: str,
        body: TransitionBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ApprovalRecord:
        try:
            return service.approve(auth, record_id, expected_revision=body.expected_revision)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except GovernanceConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/{record_id}/retire", response_model=ApprovalRecord)
    async def retire_route(
        record_id: str,
        body: TransitionBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ApprovalRecord:
        try:
            return service.retire(auth, record_id, expected_revision=body.expected_revision)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except GovernanceConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return router


__all__ = [
    "ApprovalRecord",
    "ApprovalStatus",
    "ApprovalWorkflowService",
    "ArtifactKind",
    "DraftCreateBody",
    "GovernanceConflictError",
    "TransitionBody",
    "create_governance_router",
]
