"""Security tests for V2/F7.08 multi-turn session, role-revoke, TTL, conflict, and cache isolation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.auth import compute_policy_hash
from backend.core import AuthContext, AuthorizationError
from backend.orchestration import (
    CacheKey,
    ConversationConflictError,
    ConversationStateStore,
    SessionIsolationEvidence,
    TenantSchemaCache,
)

pytestmark = pytest.mark.security


def _auth(tenant_id: str, user_id: str, roles: tuple[str, ...]) -> AuthContext:
    return AuthContext(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=frozenset(roles),
        allowed_tables=frozenset({"orders"}),
    )


def test_v2_t_f7_08_01_valid_revision_preserved_across_turns() -> None:
    """V2-T-F7.08-01: Matching tenant, user, policy, and scope advances revision cleanly."""
    store = ConversationStateStore(default_ttl_seconds=600)
    auth = _auth("tenant-a", "user-1", ("analyst",))
    scope_hash = "a" * 64
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    s1 = store.save_turn(
        session_id="sess-valid",
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        now=t0,
    )
    assert s1.revision == 1

    s2 = store.save_turn(
        session_id="sess-valid",
        auth=auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        expected_revision=1,
        now=t0 + timedelta(seconds=30),
    )
    assert s2.revision == 2

    loaded = store.load(
        "sess-valid",
        auth,
        connection_id="conn-1",
        scope_hash=scope_hash,
        now=t0 + timedelta(seconds=60),
    )
    assert loaded.revision == 2


def test_v2_t_f7_08_02_and_v2_x_09_tenant_role_ttl_conflict_and_cache_isolated() -> None:
    """V2-T-F7.08-02 & V2-X-09: Cross-tenant, revoked role, TTL expiry, and conflict fail closed."""
    store = ConversationStateStore(default_ttl_seconds=60)
    auth_a = _auth("tenant-a", "user-1", ("analyst",))
    auth_b = _auth("tenant-b", "user-2", ("analyst",))
    auth_a_revoked = _auth("tenant-a", "user-1", ("viewer",))
    scope_hash = "a" * 64
    schema_hash = "b" * 64
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    store.save_turn(
        session_id="sess-iso",
        auth=auth_a,
        connection_id="conn-1",
        scope_hash=scope_hash,
        now=t0,
    )

    # Cross-tenant read & overwrite rejected
    with pytest.raises(AuthorizationError):
        store.load("sess-iso", auth_b, connection_id="conn-1", scope_hash=scope_hash, now=t0)
    with pytest.raises(AuthorizationError):
        store.save_turn(
            session_id="sess-iso",
            auth=auth_b,
            connection_id="conn-1",
            scope_hash=scope_hash,
            now=t0,
        )

    # Stale / revoked role rejected
    with pytest.raises(AuthorizationError):
        store.load("sess-iso", auth_a_revoked, connection_id="conn-1", scope_hash=scope_hash, now=t0)

    # Concurrent stale revision rejected
    store.save_turn(
        session_id="sess-iso",
        auth=auth_a,
        connection_id="conn-1",
        scope_hash=scope_hash,
        expected_revision=1,
        now=t0 + timedelta(seconds=5),
    )
    with pytest.raises(ConversationConflictError):
        store.save_turn(
            session_id="sess-iso",
            auth=auth_a,
            connection_id="conn-1",
            scope_hash=scope_hash,
            expected_revision=1,
            now=t0 + timedelta(seconds=6),
        )

    # TTL expiration blocks resume
    with pytest.raises(AuthorizationError):
        store.load(
            "sess-iso",
            auth_a,
            connection_id="conn-1",
            scope_hash=scope_hash,
            now=t0 + timedelta(seconds=120),
        )

    # Tenant & policy cache isolation ensures stale role/other tenant cannot hit cache
    cache = TenantSchemaCache()
    key_a = CacheKey(
        tenant_id="tenant-a",
        connection_id="conn-1",
        schema_hash=schema_hash,
        policy_hash=compute_policy_hash(auth_a),
        scope_hash=scope_hash,
        model_version="hati-9b-v1",
    )
    cache.put(key_a, 'SELECT COUNT(*) FROM "orders"', now=t0)
    assert cache.get(key_a) is not None
    assert cache.get(key_a.model_copy(update={"tenant_id": "tenant-b"})) is None
    assert cache.get(key_a.model_copy(update={"policy_hash": compute_policy_hash(auth_a_revoked)})) is None

    evidence = SessionIsolationEvidence(
        valid_revision_preserved=True,
        cross_tenant_blocked=True,
        stale_role_blocked=True,
        concurrent_conflict_blocked=True,
        expired_ttl_blocked=True,
        cache_invalidation_verified=True,
    )
    assert evidence.cross_tenant_blocked and evidence.stale_role_blocked
