"""Tests for V2/F7.01 tenant/user/connection/scope-keyed conversation state."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.core import AuthContext
from backend.core.errors import AuthorizationError
from backend.orchestration import ConversationConflictError, ConversationStateStore


def test_v2_t_f7_01_01_loads_existing_session_state_for_same_owner() -> None:
    """V2-T-F7.01-01: Same authenticated owner retrieves matching scoped session state."""
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    store = ConversationStateStore(default_ttl_seconds=600)
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scope_hash = "a" * 64

    s1 = store.save_turn(
        session_id="sess-42",
        auth=auth,
        connection_id="conn-erp",
        scope_hash=scope_hash,
        now=now,
    )
    assert s1.revision == 1

    loaded = store.load(
        "sess-42",
        auth,
        connection_id="conn-erp",
        scope_hash=scope_hash,
        now=now + timedelta(minutes=2),
    )
    assert loaded.session_id == "sess-42"
    assert loaded.revision == 1

    with pytest.raises(ConversationConflictError):
        store.save_turn(
            session_id="sess-42",
            auth=auth,
            connection_id="conn-erp",
            scope_hash=scope_hash,
            expected_revision=99,
            now=now,
        )


def test_v2_t_f7_01_02_other_user_or_expired_ttl_cannot_access_session_id() -> None:
    """V2-T-F7.01-02: Other user/tenant guessing session_id or expired session is rejected."""
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    store = ConversationStateStore(default_ttl_seconds=300)
    owner = AuthContext(
        user_id="u-owner",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    store.save_turn(
        session_id="sess-secret",
        auth=owner,
        connection_id="conn-erp",
        scope_hash="b" * 64,
        now=now,
    )

    same_tenant_attacker = AuthContext(
        user_id="u-other",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    with pytest.raises(AuthorizationError):
        store.load("sess-secret", same_tenant_attacker, now=now + timedelta(seconds=10))

    with pytest.raises(AuthorizationError):
        store.load("sess-secret", owner, now=now + timedelta(minutes=10))
