"""Bounded read-only role and schema reachability health probe (V2/F6.03)."""

from __future__ import annotations

from collections.abc import Callable, Collection

from pydantic import Field

from backend.core.contracts import Contract, Dialect
from backend.core.ports import DatabaseAdapter


class ConnectionHealth(Contract):
    """Health and read-only enforcement status for a registered database connection."""

    connection_id: str = Field(min_length=1)
    dialect: Dialect
    reachable: bool
    read_only_verified: bool
    schema_reachable: bool
    ready: bool
    detail: str = ""


def probe_connection_health(
    adapter: DatabaseAdapter,
    *,
    connection_id: str,
    dialect: Dialect,
    is_read_only_role: Callable[[], bool] | None = None,
    required_tables: Collection[str] = (),
) -> ConnectionHealth:
    """Verify connection reachability, schema visibility, and read-only role."""
    try:
        snapshot = adapter.introspect()
        schema_ok = True
        if required_tables:
            existing = snapshot.table_names
            schema_ok = all(t.lower() in existing for t in required_tables)
        reachable = True
    except Exception:
        return ConnectionHealth(
            connection_id=connection_id,
            dialect=dialect,
            reachable=False,
            read_only_verified=False,
            schema_reachable=False,
            ready=False,
            detail="veritabanı şemasına erişilemedi",
        )

    if is_read_only_role is not None:
        try:
            ro_ok = bool(is_read_only_role())
        except Exception:
            ro_ok = False
    else:
        # SQLiteAdapter enforces query_only + authorizer; Postgres requires explicit read-only check.
        ro_ok = dialect is Dialect.SQLITE

    ready = reachable and schema_ok and ro_ok
    if not ro_ok:
        detail = "yazma yetkili veritabanı rolü hazır olma kontrolünden geçemedi"
    elif not schema_ok:
        detail = "gerekli şema tablolarına erişilemiyor"
    else:
        detail = "hazır"

    return ConnectionHealth(
        connection_id=connection_id,
        dialect=dialect,
        reachable=reachable,
        read_only_verified=ro_ok,
        schema_reachable=schema_ok,
        ready=ready,
        detail=detail,
    )


__all__ = ["ConnectionHealth", "probe_connection_health"]
