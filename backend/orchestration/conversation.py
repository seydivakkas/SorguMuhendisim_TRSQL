"""Tenant/user/connection/scope-keyed multi-turn conversation state store (V2/F7.01)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

from pydantic import Field

from backend.auth import compute_policy_hash
from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError, ConfigError
from backend.query_planner import LogicalPlanV2


class ConversationConflictError(ConfigError):
    """Raised when optimistic conversation state revision check fails."""


class SessionIsolationEvidence(Contract):
    """Structured security evidence confirming tenant, role, TTL, and revision isolation (V2/F7.08)."""

    valid_revision_preserved: bool
    cross_tenant_blocked: bool
    stale_role_blocked: bool
    concurrent_conflict_blocked: bool
    expired_ttl_blocked: bool
    cache_invalidation_verified: bool


class ConversationState(Contract):
    """Versioned multi-turn context bound strictly to tenant, user, connection, and scope."""

    session_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    revision: int = Field(default=1, ge=1)
    last_approved_plan: LogicalPlanV2 | None = None
    expires_at: datetime
    updated_at: datetime


class ConversationStateStore:
    """Thread-safe conversation state store enforcing caller ownership, TTL, and revision lock."""

    def __init__(self, *, default_ttl_seconds: int = 1800) -> None:
        if default_ttl_seconds < 1:
            raise ValueError("default_ttl_seconds pozitif olmalıdır.")
        self._ttl = timedelta(seconds=default_ttl_seconds)
        self._lock = threading.Lock()
        self._sessions: dict[str, ConversationState] = {}

    def save_turn(
        self,
        *,
        session_id: str,
        auth: AuthContext,
        connection_id: str,
        scope_hash: str,
        last_approved_plan: LogicalPlanV2 | None = None,
        expected_revision: int | None = None,
        now: datetime | None = None,
    ) -> ConversationState:
        """Create or advance a session turn owned strictly by ``(auth.tenant_id, auth.user_id)``."""
        ts = now or datetime.now(UTC)
        policy_hash = compute_policy_hash(auth)

        with self._lock:
            existing = self._sessions.get(session_id)
            if existing is None:
                next_rev = 1
            else:
                if existing.tenant_id != auth.tenant_id or existing.user_id != auth.user_id:
                    raise AuthorizationError("Oturum kimliği başka bir kullanıcı veya kiracıya ait.")
                if expected_revision is not None and existing.revision != expected_revision:
                    raise ConversationConflictError("Oturum sürüm çakışması.")
                next_rev = existing.revision + 1

            state = ConversationState(
                session_id=session_id,
                tenant_id=auth.tenant_id,
                user_id=auth.user_id,
                connection_id=connection_id,
                scope_hash=scope_hash,
                policy_hash=policy_hash,
                revision=next_rev,
                last_approved_plan=last_approved_plan,
                expires_at=ts + self._ttl,
                updated_at=ts,
            )
            self._sessions[session_id] = state
            return state

    def load(
        self,
        session_id: str,
        auth: AuthContext,
        *,
        connection_id: str | None = None,
        scope_hash: str | None = None,
        now: datetime | None = None,
    ) -> ConversationState:
        """Load session only if owned by caller, not expired, and matching active policy/scope."""
        ts = now or datetime.now(UTC)
        policy_hash = compute_policy_hash(auth)

        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise AuthorizationError(f"Oturum bulunamadı: {session_id}")
            if state.tenant_id != auth.tenant_id or state.user_id != auth.user_id:
                raise AuthorizationError("Başka bir kullanıcıya ait oturuma erişilemez.")
            if ts >= state.expires_at:
                raise AuthorizationError("Konuşma oturumu süresi dolmuş.")
            if connection_id is not None and state.connection_id != connection_id:
                raise AuthorizationError("Oturum farklı bir veritabanı bağlantısına bağlı.")
            if state.policy_hash != policy_hash or (
                scope_hash is not None and state.scope_hash != scope_hash
            ):
                raise AuthorizationError("Yetki politikası veya şema kapsamı değişti; oturum geçersiz.")
            return state


__all__ = [
    "ConversationConflictError",
    "ConversationState",
    "ConversationStateStore",
    "SessionIsolationEvidence",
]
