"""Multi-connection routing, active selection, and RBAC-scoped adapter resolution (UI-A05)."""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable, Collection, Mapping
from uuid import uuid4

from backend.auth import scope_schema_v2
from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    ConnectionDescriptor,
    ConnectionListItemDTO,
    ConnectionViewDTO,
    DatabaseAdapter,
    Dialect,
    GroupedForeignKey,
    SchemaSnapshot,
    SchemaSnapshotV2,
    ScopedSchemaRef,
    SelectConnectionResponseDTO,
)
from backend.database_adapters import capture_schema_snapshot_v2, probe_connection_health
from backend.orchestration.connections import AdapterFactory, ConnectionRegistry


class ActiveConnectionStore:
    """Thread-safe active connection tracker scoped strictly per ``(tenant_id, user_id)``."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: dict[tuple[str, str], str] = {}

    def get(self, tenant_id: str, user_id: str) -> str | None:
        with self._lock:
            return self._active.get((tenant_id, user_id))

    def set(self, tenant_id: str, user_id: str, connection_id: str) -> None:
        with self._lock:
            self._active[(tenant_id, user_id)] = connection_id

    def clear_for_tenant(self, tenant_id: str, connection_id: str | None = None) -> None:
        with self._lock:
            keys = [
                k
                for k, cid in self._active.items()
                if k[0] == tenant_id and (connection_id is None or cid == connection_id)
            ]
            for key in keys:
                self._active.pop(key, None)


def _group_fks_by_table(schema: SchemaSnapshot) -> dict[str, tuple[GroupedForeignKey, ...]]:
    """Group multi-column foreign keys sharing a target table into composite GroupedForeignKeys."""
    out: dict[str, tuple[GroupedForeignKey, ...]] = {}
    for tbl in schema.tables:
        if not tbl.foreign_keys:
            continue
        by_ref: dict[str, list[tuple[str, str]]] = {}
        for fk in tbl.foreign_keys:
            pair = (fk.column, fk.ref_column)
            bucket = by_ref.setdefault(fk.ref_table, [])
            if pair not in bucket:
                bucket.append(pair)
        grouped = tuple(
            GroupedForeignKey(
                constraint_name=f"fk_{tbl.unqualified_name}_{idx}_{ref_table}",
                columns=tuple(p[0] for p in pairs),
                ref_table=ref_table,
                ref_columns=tuple(p[1] for p in pairs),
            )
            for idx, (ref_table, pairs) in enumerate(by_ref.items(), start=1)
        )
        out[tbl.qualified_name.lower()] = grouped
        out[tbl.unqualified_name.lower()] = grouped
    return out


class StudioConnectionService:
    """Tenant-isolated multi-connection registry, selection, and schema resolution service."""

    def __init__(
        self,
        *,
        registry: ConnectionRegistry,
        default_factory: AdapterFactory,
        connection_owners: Mapping[str, str | Collection[str]] | None = None,
        enforce_ownership: bool = False,
        active_store: ActiveConnectionStore | None = None,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._registry = registry
        self._default_factory = default_factory
        self._owners = connection_owners
        self._enforce_ownership = enforce_ownership
        self._active = active_store or ActiveConnectionStore()
        self._audit = audit_sink

    @property
    def registry(self) -> ConnectionRegistry:
        return self._registry

    def _is_owner_allowed(self, auth: AuthContext, connection_id: str) -> bool:
        if self._owners is None:
            return not self._enforce_ownership
        entry = self._owners.get(connection_id)
        if entry is None:
            return False
        if isinstance(entry, str):
            return entry == auth.tenant_id
        return auth.tenant_id in entry

    def _assert_ownership(self, auth: AuthContext, connection_id: str) -> None:
        if not self._is_owner_allowed(auth, connection_id):
            raise AuthorizationError(
                f"Kiracı '{auth.tenant_id}' için '{connection_id}' bağlantısına erişim yetkisi yok."
            )

    def _record_audit(self, auth: AuthContext, action: str, connection_id: str, status: str) -> None:
        if self._audit is None:
            return
        self._audit.emit(
            AuditEvent(
                request_id=uuid4(),
                stage="connection_v2",
                status=status,
                user_id=auth.user_id,
                tenant_id=auth.tenant_id,
                details={"action": action, "connection_id": connection_id},
            )
        )

    def _to_item(self, desc: ConnectionDescriptor, *, probe_ready: bool = False) -> ConnectionListItemDTO:
        ready: bool | None = None
        if probe_ready:
            try:
                adapter = self._registry.resolve(desc.tenant_id, desc.connection_id)
                health = probe_connection_health(
                    adapter,
                    connection_id=desc.connection_id,
                    dialect=desc.dialect,
                )
                ready = health.ready
            except Exception:
                ready = False
        return ConnectionListItemDTO(
            connection_id=desc.connection_id,
            dialect=desc.dialect,
            allowed_schemas=desc.allowed_schemas,
            revision=desc.revision,
            enabled=desc.enabled,
            ready=ready,
        )

    def list_connections(self, auth: AuthContext) -> ConnectionViewDTO:
        """Return enabled connections authorized for ``auth.tenant_id`` (never secret_ref/DSN)."""
        descriptors = [
            d
            for d in self._registry.list_for_tenant(auth.tenant_id)
            if self._is_owner_allowed(auth, d.connection_id)
        ]
        items = tuple(self._to_item(d) for d in descriptors)
        active = self._active.get(auth.tenant_id, auth.user_id)
        valid_ids = {d.connection_id for d in descriptors}
        if active not in valid_ids:
            active = descriptors[0].connection_id if descriptors else None
        is_admin = "admin" in {r.lower() for r in auth.roles}
        return ConnectionViewDTO(
            active_connection_id=active,
            connections=items,
            can_manage_connections=is_admin,
        )

    def create_connection(
        self,
        auth: AuthContext,
        *,
        connection_id: str,
        dialect: Dialect,
        secret_ref: str,
        allowed_schemas: tuple[str, ...] = ("public",),
        enabled: bool = True,
        factory: AdapterFactory | None = None,
    ) -> ConnectionListItemDTO:
        """Register a new tenant-scoped connection (admin only; rejects plaintext DSNs)."""
        if "admin" not in {r.lower() for r in auth.roles}:
            raise AuthorizationError("Bağlantı oluşturmak için yönetici (admin) yetkisi gereklidir.")
        descriptor = ConnectionDescriptor(
            connection_id=connection_id,
            tenant_id=auth.tenant_id,
            dialect=dialect,
            secret_ref=secret_ref,
            allowed_schemas=allowed_schemas,
            revision=1,
            enabled=enabled,
        )
        self._registry.register(descriptor, factory or self._default_factory)
        self._record_audit(auth, "create", descriptor.connection_id, "created")
        return self._to_item(descriptor)

    def select_connection(self, auth: AuthContext, connection_id: str) -> SelectConnectionResponseDTO:
        """Validate ownership and enabled state, update active selection, return scope revision."""
        self._assert_ownership(auth, connection_id)
        desc = self._registry.get_descriptor(auth.tenant_id, connection_id)
        if not desc.enabled:
            raise AuthorizationError(f"Veritabanı bağlantısı devre dışı: {connection_id}")
        _, _, _, scoped = self.resolve_scoped_schema(auth, connection_id)
        self._active.set(auth.tenant_id, auth.user_id, connection_id)
        self._record_audit(auth, "select", connection_id, "selected")
        return SelectConnectionResponseDTO(
            active_connection_id=connection_id,
            connection=self._to_item(desc, probe_ready=True),
            server_scope_revision=f"{scoped.scope_hash[:16]}:r{desc.revision}",
        )

    def resolve_adapter(self, auth: AuthContext, connection_id: str) -> DatabaseAdapter:
        """Resolve exact DatabaseAdapter for ``(auth.tenant_id, connection_id)`` without fallback."""
        self._assert_ownership(auth, connection_id)
        return self._registry.resolve(auth.tenant_id, connection_id)

    def resolve_schema(
        self,
        auth: AuthContext,
        connection_id: str,
        *,
        now: Callable[[], object] | None = None,
    ) -> tuple[ConnectionDescriptor, SchemaSnapshot, SchemaSnapshotV2]:
        """Introspect live ``SchemaSnapshot`` and ``SchemaSnapshotV2`` for ``connection_id``."""
        del now
        self._assert_ownership(auth, connection_id)
        desc = self._registry.get_descriptor(auth.tenant_id, connection_id)
        if not desc.enabled:
            raise AuthorizationError(f"Veritabanı bağlantısı devre dışı: {connection_id}")
        adapter = self._registry.resolve(auth.tenant_id, connection_id)
        base_schema = adapter.introspect()
        grouped_fks = _group_fks_by_table(base_schema)
        snap_v2 = capture_schema_snapshot_v2(
            adapter,
            connection_id=connection_id,
            tenant_id=auth.tenant_id,
            grouped_fks_by_table=grouped_fks,
        )
        return desc, base_schema, snap_v2

    def resolve_scoped_schema(
        self,
        auth: AuthContext,
        connection_id: str,
    ) -> tuple[ConnectionDescriptor, SchemaSnapshot, SchemaSnapshotV2, ScopedSchemaRef]:
        """Return descriptor, full snapshot, V2 snapshot, and RBAC-scoped schema reference."""
        desc, base_schema, snap_v2 = self.resolve_schema(auth, connection_id)
        scoped = scope_schema_v2(snap_v2, auth)
        return desc, base_schema, snap_v2, scoped


def seed_registry_from_single_adapter(
    registry: ConnectionRegistry,
    *,
    adapter: DatabaseAdapter,
    connection_owners: Mapping[str, str | Collection[str]] | None,
    secret_ref: str = "env:TRSQL_DB_REF",  # noqa: S107
) -> None:
    """Seed fallback single-adapter entries when ``create_app`` has no explicit registry."""
    if not connection_owners:
        return

    def _adapter_factory(_desc: ConnectionDescriptor) -> DatabaseAdapter:
        return adapter

    for conn_id, owners in connection_owners.items():
        tenant_list = (owners,) if isinstance(owners, str) else tuple(owners)
        for tenant_id in tenant_list:
            desc = ConnectionDescriptor(
                connection_id=conn_id,
                tenant_id=tenant_id,
                dialect=adapter.dialect,
                secret_ref=secret_ref,
                allowed_schemas=("public",) if adapter.dialect is Dialect.POSTGRES else ("main",),
                revision=1,
                enabled=True,
            )
            with contextlib.suppress(ConfigError):
                registry.register(desc, _adapter_factory)


__all__ = [
    "ActiveConnectionStore",
    "StudioConnectionService",
    "seed_registry_from_single_adapter",
]
