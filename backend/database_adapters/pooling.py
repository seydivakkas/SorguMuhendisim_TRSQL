"""Tenant/connection/role-keyed connection pooling with RLS reset and discard (V2/F6.05)."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from typing import Protocol

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ExecutionError


class PooledConnection(Protocol):
    """Minimal lifecycle protocol for a pooled database connection."""

    def apply_rls_context(self, tenant_id: str, user_id: str) -> None: ...
    def reset_and_rollback(self) -> None: ...
    def close(self) -> None: ...


class PoolLease(Contract):
    """Immutable lease metadata binding a pooled connection to a tenant/role/request."""

    lease_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    db_role: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    reused: bool = False
    acquired_at: datetime


class TenantConnectionPool:
    """Bounded pool keyed by ``(tenant_id, connection_id, db_role)`` with fail-safe discard."""

    def __init__(
        self,
        factory: Callable[[str, str, str], PooledConnection],
        *,
        max_per_key: int = 4,
    ) -> None:
        if max_per_key <= 0:
            raise ValueError("max_per_key pozitif olmalıdır.")
        self._factory = factory
        self._max_per_key = max_per_key
        self._lock = threading.Lock()
        self._idle: dict[tuple[str, str, str], list[PooledConnection]] = {}
        self._in_use: dict[tuple[str, str, str], int] = {}
        self._discarded_count = 0

    @property
    def discarded_count(self) -> int:
        with self._lock:
            return self._discarded_count

    def idle_count(self, tenant_id: str, connection_id: str, db_role: str) -> int:
        with self._lock:
            return len(self._idle.get((tenant_id, connection_id, db_role), ()))

    @contextmanager
    def acquire(
        self,
        *,
        tenant_id: str,
        connection_id: str,
        db_role: str,
        user_id: str,
        now: Callable[[], datetime] | None = None,
    ) -> Iterator[tuple[PoolLease, PooledConnection]]:
        """Acquire a connection scoped strictly to ``(tenant_id, connection_id, db_role)``."""
        key = (tenant_id, connection_id, db_role)
        with self._lock:
            idle_list = self._idle.setdefault(key, [])
            active = self._in_use.get(key, 0)
            reused = bool(idle_list)
            if reused:
                conn = idle_list.pop()
            else:
                if active >= self._max_per_key:
                    raise ExecutionError(
                        f"Bağlantı havuzu kapasitesi dolu ({connection_id}/{db_role}); zaman aşımı."
                    )
                conn = self._factory(tenant_id, connection_id, db_role)
            self._in_use[key] = active + 1

        discard = False
        try:
            conn.apply_rls_context(tenant_id, user_id)
            lease = PoolLease(
                lease_id=uuid.uuid4().hex,
                tenant_id=tenant_id,
                connection_id=connection_id,
                db_role=db_role,
                user_id=user_id,
                reused=reused,
                acquired_at=(now() if now is not None else datetime.now(UTC)),
            )
            yield lease, conn
        except BaseException:
            discard = True
            raise
        finally:
            if not discard:
                try:
                    conn.reset_and_rollback()
                except Exception:
                    discard = True

            with self._lock:
                self._in_use[key] = max(0, self._in_use.get(key, 1) - 1)
                if discard:
                    self._discarded_count += 1
                else:
                    self._idle.setdefault(key, []).append(conn)

            if discard:
                with suppress(Exception):
                    conn.close()


__all__ = ["PoolLease", "PooledConnection", "TenantConnectionPool"]
