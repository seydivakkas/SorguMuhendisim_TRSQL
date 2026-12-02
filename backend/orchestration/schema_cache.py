"""Tenant/connection/schema/policy/model-versioned cache with atomic diff invalidation (V2/F1.09)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

from pydantic import Field

from backend.core import Contract
from backend.schema_intelligence import SchemaDiff


class CacheKey(Contract):
    """Strict isolation cache key across tenant, connection, schema, policy, and model."""

    tenant_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_version: str = Field(min_length=1)


class CachedPlanArtifact(Contract):
    """Immutable cached artifact tied to an exact :class:`CacheKey`."""

    key: CacheKey
    sql_template: str = Field(min_length=1)
    cached_at: datetime


class TenantSchemaCache:
    """Thread-safe schema-diff-aware cache prohibiting cross-tenant hits."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[CacheKey, CachedPlanArtifact] = {}

    def put(
        self,
        key: CacheKey,
        sql_template: str,
        *,
        now: datetime | None = None,
    ) -> CachedPlanArtifact:
        """Store an artifact under an exact tenant/policy/schema/model key."""
        entry = CachedPlanArtifact(
            key=key,
            sql_template=sql_template,
            cached_at=now or datetime.now(UTC),
        )
        with self._lock:
            self._store[key] = entry
        return entry

    def get(self, key: CacheKey) -> CachedPlanArtifact | None:
        """Return entry only if every tenant, connection, schema, policy, and model field matches."""
        with self._lock:
            return self._store.get(key)

    def invalidate_on_diff(
        self,
        *,
        tenant_id: str,
        connection_id: str,
        diff: SchemaDiff,
    ) -> int:
        """Atomically purge stale entries matching ``diff.previous_schema_hash`` when schema changed."""
        if not diff.has_changes:
            return 0
        with self._lock:
            stale_keys = [
                k
                for k in self._store
                if k.tenant_id == tenant_id
                and k.connection_id == connection_id
                and k.schema_hash != diff.current_schema_hash
            ]
            for k in stale_keys:
                self._store.pop(k, None)
            return len(stale_keys)

    def invalidate_tenant(self, tenant_id: str) -> int:
        """Remove all cached entries belonging to ``tenant_id``."""
        with self._lock:
            keys = [k for k in self._store if k.tenant_id == tenant_id]
            for k in keys:
                self._store.pop(k, None)
            return len(keys)

    def clear(self) -> None:
        """Remove all cached entries (e.g., after a global role policy revision)."""
        with self._lock:
            self._store.clear()


__all__ = [
    "CacheKey",
    "CachedPlanArtifact",
    "TenantSchemaCache",
]
