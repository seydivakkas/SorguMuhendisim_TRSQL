"""Tenant-isolated database connection registry (V2/F6.01, ADR-0001)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass

from backend.core.contracts import ConnectionDescriptor
from backend.core.errors import AuthorizationError, ConfigError
from backend.core.ports import DatabaseAdapter

AdapterFactory = Callable[[ConnectionDescriptor], DatabaseAdapter]


class ConnectionConflictError(ConfigError):
    """Raised on optimistic revision mismatch or active-job connection deletion."""


@dataclass(frozen=True)
class _RegisteredConnection:
    descriptor: ConnectionDescriptor
    factory: AdapterFactory


class ConnectionRegistry:
    """Registry mapping ``(tenant_id, connection_id)`` to an isolated ``DatabaseAdapter``."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str], _RegisteredConnection] = {}
        self._adapters: dict[tuple[str, str, int], DatabaseAdapter] = {}

    def register(
        self,
        descriptor: ConnectionDescriptor,
        factory: AdapterFactory,
    ) -> None:
        """Register a unique ``(tenant_id, connection_id)`` descriptor and adapter factory."""
        key = (descriptor.tenant_id, descriptor.connection_id)
        with self._lock:
            if key in self._entries:
                raise ConfigError(
                    f"Bağlantı zaten kayıtlı: {descriptor.tenant_id}/{descriptor.connection_id}"
                )
            self._entries[key] = _RegisteredConnection(descriptor=descriptor, factory=factory)

    def get_descriptor(self, tenant_id: str, connection_id: str) -> ConnectionDescriptor:
        """Look up a registered connection descriptor or fail closed."""
        with self._lock:
            entry = self._entries.get((tenant_id, connection_id))
        if entry is None:
            raise AuthorizationError(
                f"Bağlantı bulunamadı veya bu kiracı için yetkili değil: {connection_id}"
            )
        return entry.descriptor

    def list_for_tenant(self, tenant_id: str) -> tuple[ConnectionDescriptor, ...]:
        """List all enabled descriptors belonging to ``tenant_id``."""
        with self._lock:
            return tuple(
                entry.descriptor
                for (tid, _cid), entry in sorted(self._entries.items())
                if tid == tenant_id and entry.descriptor.enabled
            )

    def resolve(self, tenant_id: str, connection_id: str) -> DatabaseAdapter:
        """Resolve the exact adapter for ``(tenant_id, connection_id)``; never falls back."""
        with self._lock:
            entry = self._entries.get((tenant_id, connection_id))
            if entry is None:
                raise AuthorizationError(f"Bilinmeyen veya yetkisiz veritabanı bağlantısı: {connection_id}")
            desc = entry.descriptor
            if not desc.enabled:
                raise AuthorizationError(f"Veritabanı bağlantısı devre dışı: {connection_id}")

            cache_key = (desc.tenant_id, desc.connection_id, desc.revision)
            adapter = self._adapters.get(cache_key)
            if adapter is None:
                adapter = entry.factory(desc)
                self._adapters[cache_key] = adapter
            return adapter

    def update_descriptor(
        self,
        descriptor: ConnectionDescriptor,
        *,
        expected_revision: int,
        factory: AdapterFactory | None = None,
    ) -> ConnectionDescriptor:
        """Optimistically update descriptor when ``expected_revision`` matches."""
        key = (descriptor.tenant_id, descriptor.connection_id)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                raise AuthorizationError(
                    f"Bağlantı bulunamadı veya bu kiracı için yetkili değil: {descriptor.connection_id}"
                )
            if entry.descriptor.revision != expected_revision:
                raise ConnectionConflictError(
                    "Bağlantı sürüm çakışması: güncel sürüm beklentiyle eşleşmiyor."
                )
            bumped = descriptor.model_copy(update={"revision": expected_revision + 1})
            self._entries[key] = _RegisteredConnection(
                descriptor=bumped,
                factory=factory or entry.factory,
            )
            return bumped

    def remove(
        self,
        tenant_id: str,
        connection_id: str,
        *,
        expected_revision: int,
        active_jobs: int = 0,
    ) -> ConnectionDescriptor:
        """Delete connection only if no active jobs exist and revision matches."""
        if active_jobs < 0:
            raise ValueError("active_jobs negatif olamaz.")
        key = (tenant_id, connection_id)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                raise AuthorizationError(
                    f"Bağlantı bulunamadı veya bu kiracı için yetkili değil: {connection_id}"
                )
            if active_jobs > 0:
                raise ConnectionConflictError("Etkin sorgu işleri sürerken veritabanı bağlantısı silinemez.")
            if entry.descriptor.revision != expected_revision:
                raise ConnectionConflictError(
                    "Bağlantı sürüm çakışması: güncel sürüm beklentiyle eşleşmiyor."
                )
            removed = self._entries.pop(key)
            stale_keys = [k for k in self._adapters if k[0] == tenant_id and k[1] == connection_id]
            for k in stale_keys:
                self._adapters.pop(k, None)
            return removed.descriptor


__all__ = ["AdapterFactory", "ConnectionConflictError", "ConnectionRegistry"]
