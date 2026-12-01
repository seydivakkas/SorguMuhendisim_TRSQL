"""Security tests for V2/F8.01 — Tenant scope, override rejection, and cache isolation."""

from __future__ import annotations

import pytest

from backend.auth import resolve_tenant_scope, scoped_cache_key
from backend.core.contracts import AuthContext
from backend.core.errors import AuthorizationError


@pytest.mark.security
def test_v2_f8_01_two_tenants_have_isolated_scopes_and_rls_gucs() -> None:
    """V2-T-F8.01-01: Two authenticated tenants obtain distinct scopes and RLS bindings."""
    auth_a = AuthContext(
        user_id="u-a",
        tenant_id="tenant-a",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )
    auth_b = AuthContext(
        user_id="u-b",
        tenant_id="tenant-b",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )

    scope_a = resolve_tenant_scope(auth_a)
    scope_b = resolve_tenant_scope(auth_b)
    assert scope_a.tenant_id == "tenant-a"
    assert scope_b.tenant_id == "tenant-b"
    assert dict(scope_a.rls_gucs)["app.tenant_id"] == "tenant-a"
    assert dict(scope_b.rls_gucs)["app.tenant_id"] == "tenant-b"


@pytest.mark.security
def test_v2_f8_01_client_tenant_override_and_cross_tenant_cache_rejected() -> None:
    """V2-T-F8.01-02: Client tenant override raises AuthorizationError; cache keys never collide."""
    auth_a = AuthContext(
        user_id="u-a",
        tenant_id="tenant-a",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )
    auth_b = AuthContext(
        user_id="u-b",
        tenant_id="tenant-b",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )

    with pytest.raises(AuthorizationError, match="uyuşmuyor"):
        resolve_tenant_scope(auth_a, claimed_tenant_id="tenant-b")

    scope_a = resolve_tenant_scope(auth_a)
    scope_b = resolve_tenant_scope(auth_b)
    assert scoped_cache_key(tenant_scope=scope_a, resource_key="schema:v1") != scoped_cache_key(
        tenant_scope=scope_b, resource_key="schema:v1"
    )
