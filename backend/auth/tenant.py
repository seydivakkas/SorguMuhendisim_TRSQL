"""Tenant isolation scope, override rejection, and cross-tenant cache keying (V2/F8.01)."""

from __future__ import annotations

import hashlib
import json

from pydantic import Field

from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError


class TenantScope(Contract):
    """Authoritative tenant scope derived strictly from authenticated ``AuthContext``."""

    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_revision: int = Field(default=1, ge=1)
    rls_gucs: tuple[tuple[str, str], ...] = ()


def compute_policy_hash(auth: AuthContext) -> str:
    """Compute canonical SHA-256 of the effective authorization policy for cache isolation."""
    payload = {
        "tenant_id": auth.tenant_id,
        "roles": sorted(auth.roles),
        "allowed_tables": sorted(auth.allowed_tables),
        "denied_columns": sorted(auth.denied_columns),
        "max_rows": auth.max_rows,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def resolve_tenant_scope(
    auth: AuthContext,
    *,
    claimed_tenant_id: str | None = None,
    policy_hash: str | None = None,
    scope_revision: int = 1,
) -> TenantScope:
    """Derive ``TenantScope`` from ``auth``; reject any conflicting client tenant override."""
    if claimed_tenant_id is not None:
        cleaned = claimed_tenant_id.strip()
        if cleaned and cleaned != auth.tenant_id:
            raise AuthorizationError(
                "İstemci tarafından gönderilen kiracı kimliği doğrulanmış oturumla uyuşmuyor."
            )
    effective_policy_hash = policy_hash or compute_policy_hash(auth)
    rls_gucs = (
        ("app.tenant_id", auth.tenant_id),
        ("app.user_id", auth.user_id),
    )
    return TenantScope(
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
        policy_hash=effective_policy_hash,
        scope_revision=scope_revision,
        rls_gucs=rls_gucs,
    )


def scoped_cache_key(*, tenant_scope: TenantScope, resource_key: str) -> str:
    """Build a tenant-, policy-, and revision-isolated cache key."""
    raw = f"{tenant_scope.tenant_id}:{tenant_scope.policy_hash}:r{tenant_scope.scope_revision}:{resource_key}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


__all__ = [
    "TenantScope",
    "compute_policy_hash",
    "resolve_tenant_scope",
    "scoped_cache_key",
]
