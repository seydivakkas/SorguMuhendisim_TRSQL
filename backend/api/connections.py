"""Admin-only tenant-scoped Connection Management CRUD API with audit & conflict checks (V2/F6.02)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from backend.api.rate_limit import RateLimiter
from backend.core.contracts import AuditEvent, AuthContext, ConnectionDescriptor, Dialect
from backend.core.errors import AuthorizationError, ConfigError
from backend.core.ports import AuditSink
from backend.orchestration import (
    AdapterFactory,
    ConnectionConflictError,
    ConnectionRegistry,
)


class AuthProvider(Protocol):
    """Protocol for authenticating bearer tokens into :class:`AuthContext`."""

    def authenticate(self, token: str | None) -> AuthContext: ...


class ConnectionCreateBody(BaseModel):
    """Request payload for creating a connection without raw DSN strings."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=1)
    dialect: Dialect
    secret_ref: str = Field(min_length=1)
    allowed_schemas: tuple[str, ...] = ("public",)
    enabled: bool = True


class ConnectionUpdateBody(BaseModel):
    """Optimistic-concurrency update payload for an existing connection."""

    model_config = ConfigDict(extra="forbid")

    dialect: Dialect
    secret_ref: str = Field(min_length=1)
    allowed_schemas: tuple[str, ...] = ("public",)
    enabled: bool = True
    expected_revision: int = Field(ge=1)


class ConnectionSummary(BaseModel):
    """Masked metadata view returned to callers (never returns raw DSN or passwords)."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str
    tenant_id: str
    dialect: Dialect
    secret_ref: str
    allowed_schemas: tuple[str, ...]
    revision: int
    enabled: bool


def _to_summary(desc: ConnectionDescriptor) -> ConnectionSummary:
    return ConnectionSummary(
        connection_id=desc.connection_id,
        tenant_id=desc.tenant_id,
        dialect=desc.dialect,
        secret_ref=desc.secret_ref,
        allowed_schemas=desc.allowed_schemas,
        revision=desc.revision,
        enabled=desc.enabled,
    )


class ConnectionAdminService:
    """Tenant-isolated CRUD service for database connections enforcing admin role and audit logging."""

    def __init__(
        self,
        registry: ConnectionRegistry,
        default_factory: AdapterFactory,
        *,
        audit_sink: AuditSink | None = None,
        active_job_counter: Callable[[str, str], int] | None = None,
    ) -> None:
        self._registry = registry
        self._default_factory = default_factory
        self._audit = audit_sink
        self._active_jobs = active_job_counter or (lambda _tid, _cid: 0)

    def _require_admin(self, auth: AuthContext) -> None:
        if "admin" not in {r.lower() for r in auth.roles}:
            raise AuthorizationError("Bağlantı yönetimi için yönetici (admin) yetkisi gereklidir.")

    def _record_audit(self, auth: AuthContext, action: str, connection_id: str, status: str) -> None:
        if self._audit is None:
            return
        self._audit.emit(
            AuditEvent(
                request_id=uuid4(),
                stage="connection_admin",
                status=status,
                user_id=auth.user_id,
                tenant_id=auth.tenant_id,
                details={"action": action, "connection_id": connection_id},
            )
        )

    def list_connections(self, auth: AuthContext) -> tuple[ConnectionSummary, ...]:
        """List enabled connections belonging to ``auth.tenant_id``."""
        self._require_admin(auth)
        return tuple(_to_summary(d) for d in self._registry.list_for_tenant(auth.tenant_id))

    def create_connection(
        self,
        auth: AuthContext,
        body: ConnectionCreateBody,
        *,
        factory: AdapterFactory | None = None,
    ) -> ConnectionSummary:
        """Register a new tenant-scoped connection and record an audit event."""
        self._require_admin(auth)
        descriptor = ConnectionDescriptor(
            connection_id=body.connection_id,
            tenant_id=auth.tenant_id,
            dialect=body.dialect,
            secret_ref=body.secret_ref,
            allowed_schemas=body.allowed_schemas,
            revision=1,
            enabled=body.enabled,
        )
        self._registry.register(descriptor, factory or self._default_factory)
        self._record_audit(auth, "create", descriptor.connection_id, "created")
        return _to_summary(descriptor)

    def update_connection(
        self,
        auth: AuthContext,
        connection_id: str,
        body: ConnectionUpdateBody,
    ) -> ConnectionSummary:
        """Update connection with optimistic ``expected_revision`` validation."""
        self._require_admin(auth)
        descriptor = ConnectionDescriptor(
            connection_id=connection_id,
            tenant_id=auth.tenant_id,
            dialect=body.dialect,
            secret_ref=body.secret_ref,
            allowed_schemas=body.allowed_schemas,
            revision=body.expected_revision,
            enabled=body.enabled,
        )
        updated = self._registry.update_descriptor(
            descriptor,
            expected_revision=body.expected_revision,
        )
        self._record_audit(auth, "update", connection_id, f"rev_{updated.revision}")
        return _to_summary(updated)

    def delete_connection(
        self,
        auth: AuthContext,
        connection_id: str,
        *,
        expected_revision: int,
    ) -> ConnectionSummary:
        """Delete a connection if no active jobs are running and revision matches."""
        self._require_admin(auth)
        active = self._active_jobs(auth.tenant_id, connection_id)
        removed = self._registry.remove(
            auth.tenant_id,
            connection_id,
            expected_revision=expected_revision,
            active_jobs=active,
        )
        self._record_audit(auth, "delete", connection_id, "deleted")
        return _to_summary(removed)


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if authorization[:7].lower() == "bearer ":
        return authorization[7:].strip() or None
    return None


def create_connections_router(
    service: ConnectionAdminService,
    auth_provider: AuthProvider,
    *,
    auth_failure_limiter: RateLimiter | None = None,
) -> APIRouter:
    """Build FastAPI router exposing tenant-isolated admin connection CRUD routes."""
    router = APIRouter(prefix="/v1/connections", tags=["connections"])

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

    @router.get("", response_model=list[ConnectionSummary])
    async def list_route(auth: AuthContext = Depends(current_auth)) -> list[ConnectionSummary]:
        try:
            return list(service.list_connections(auth))
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @router.post("", response_model=ConnectionSummary, status_code=201)
    async def create_route(
        body: ConnectionCreateBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ConnectionSummary:
        try:
            return service.create_connection(auth, body)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ConfigError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.put("/{connection_id}", response_model=ConnectionSummary)
    async def update_route(
        connection_id: str,
        body: ConnectionUpdateBody,
        auth: AuthContext = Depends(current_auth),
    ) -> ConnectionSummary:
        try:
            return service.update_connection(auth, connection_id, body)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ConnectionConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.delete("/{connection_id}", response_model=ConnectionSummary)
    async def delete_route(
        connection_id: str,
        expected_revision: int = Query(ge=1),
        auth: AuthContext = Depends(current_auth),
    ) -> ConnectionSummary:
        try:
            return service.delete_connection(auth, connection_id, expected_revision=expected_revision)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ConnectionConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return router


__all__ = [
    "ConnectionAdminService",
    "ConnectionCreateBody",
    "ConnectionSummary",
    "ConnectionUpdateBody",
    "create_connections_router",
]
