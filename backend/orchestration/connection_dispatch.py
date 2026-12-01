"""Tenant- and scope-bound database connection dispatching with zero fallback (V2/F6.10)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from pydantic import Field

from backend.auth import compute_policy_hash
from backend.core import AuthContext, Contract, Dialect, ScopedSchemaRef
from backend.core.errors import AuthorizationError
from backend.core.ports import DatabaseAdapter
from backend.orchestration.connections import ConnectionRegistry


class ExecutionContext(Contract):
    """Single immutable context binding request, tenant, connection, schema, policy, and scope hashes."""

    request_id: UUID
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    dialect: Dialect
    issued_at: datetime


class DispatchedConnection(Contract):
    """Bundle tying verified :class:`ExecutionContext` with the resolved adapter identity."""

    context: ExecutionContext
    resolved_tenant_id: str
    resolved_connection_id: str


class ConnectionDispatcher:
    """Dispatches tenant/connection requests strictly inside verified RBAC & scope boundaries."""

    def __init__(self, registry: ConnectionRegistry) -> None:
        self._registry = registry

    def bind_context(
        self,
        *,
        request_id: UUID,
        auth: AuthContext,
        connection_id: str,
        scoped: ScopedSchemaRef,
        expected_scope_hash: str | None = None,
        now: datetime | None = None,
    ) -> ExecutionContext:
        """Verify tenant, connection, policy_hash, and scope_hash agreement before execution."""
        if scoped.tenant_id != auth.tenant_id:
            raise AuthorizationError("Kiracı bağlamı kapsamlı şema ile uyuşmuyor.")
        if scoped.connection_id != connection_id:
            raise AuthorizationError("Planlanan bağlantı kimliği istenen bağlantı ile uyuşmuyor.")

        auth_policy_hash = compute_policy_hash(auth)
        if scoped.policy_hash != auth_policy_hash:
            raise AuthorizationError("Politika özeti güncel oturumla uyuşmuyor.")

        if expected_scope_hash is not None and scoped.scope_hash != expected_scope_hash:
            raise AuthorizationError("Önbellek/plan kapsam özeti mevcut yetki kapsamıyla uyuşmuyor.")

        descriptor = self._registry.get_descriptor(auth.tenant_id, connection_id)
        if descriptor.dialect != scoped.dialect:
            raise AuthorizationError("Bağlantı diyalekti kapsamlı şema diyalekti ile uyuşmuyor.")

        return ExecutionContext(
            request_id=request_id,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            schema_hash=scoped.schema_hash,
            policy_hash=scoped.policy_hash,
            scope_hash=scoped.scope_hash,
            dialect=descriptor.dialect,
            issued_at=now or datetime.now(UTC),
        )

    def dispatch(
        self,
        *,
        request_id: UUID,
        auth: AuthContext,
        connection_id: str,
        scoped: ScopedSchemaRef,
        expected_scope_hash: str | None = None,
        now: datetime | None = None,
    ) -> tuple[ExecutionContext, DatabaseAdapter]:
        """Bind context and resolve exact tenant adapter; never falls back across DBs."""
        ctx = self.bind_context(
            request_id=request_id,
            auth=auth,
            connection_id=connection_id,
            scoped=scoped,
            expected_scope_hash=expected_scope_hash,
            now=now,
        )
        adapter = self._registry.resolve(ctx.tenant_id, ctx.connection_id)
        return ctx, adapter


__all__ = [
    "ConnectionDispatcher",
    "DispatchedConnection",
    "ExecutionContext",
]
