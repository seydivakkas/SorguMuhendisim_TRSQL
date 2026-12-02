"""Deterministic role-to-capability derivation for Studio V2 UI and API gates."""

from __future__ import annotations

from collections.abc import Collection

_VIEWER_CAPS: frozenset[str] = frozenset(
    {
        "overview:read",
        "workspace:read",
        "schema:read",
        "history:read",
        "dashboard:read",
        "audit:read_scoped",
        "security:read_scoped",
    }
)

_ANALYST_CAPS: frozenset[str] = _VIEWER_CAPS | frozenset(
    {
        "query:plan",
        "query:approve",
        "query:execute",
        "sql:explain",
        "sql:validate",
        "sql:edit",
        "knowledge:read",
        "knowledge:draft",
        "metrics_catalog:read",
        "feedback:submit",
        "dashboard:drilldown",
        "exports:create",
        "benchmarks:read",
        "compare:read",
    }
)

_EXPORTER_CAPS: frozenset[str] = frozenset({"exports:create"})

_STEWARD_CAPS: frozenset[str] = _ANALYST_CAPS | frozenset(
    {
        "knowledge:approve",
        "metrics_catalog:activate",
    }
)

_OPERATOR_CAPS: frozenset[str] = _ANALYST_CAPS | frozenset(
    {
        "health:details",
        "runtime:read",
        "runtime:swap",
        "benchmarks:run",
    }
)

_ADMIN_CAPS: frozenset[str] = (
    _STEWARD_CAPS
    | _OPERATOR_CAPS
    | _EXPORTER_CAPS
    | frozenset(
        {
            "connections:manage",
            "metrics:read",
            "audit:read_global",
            "security:manage",
            "release:manage",
        }
    )
)

_RELEASE_OWNER_CAPS: frozenset[str] = frozenset(
    {
        "release:manage",
        "release:approve",
        "release:rollback",
    }
)

_ROLE_CAPABILITY_MAP: dict[str, frozenset[str]] = {
    "viewer": _VIEWER_CAPS,
    "analyst": _ANALYST_CAPS,
    "exporter": _EXPORTER_CAPS,
    "steward": _STEWARD_CAPS,
    "approver": _STEWARD_CAPS,
    "operator": _OPERATOR_CAPS,
    "admin": _ADMIN_CAPS,
    "release_owner": _RELEASE_OWNER_CAPS,
    "owner": _RELEASE_OWNER_CAPS,
}


def derive_capabilities(roles: Collection[str]) -> tuple[str, ...]:
    """Deterministically derive sorted capability strings from an actor's server roles."""
    caps: set[str] = set()
    for role in roles:
        norm = role.strip().lower()
        caps.update(_ROLE_CAPABILITY_MAP.get(norm, ()))
    return tuple(sorted(caps))


__all__ = ["derive_capabilities"]
