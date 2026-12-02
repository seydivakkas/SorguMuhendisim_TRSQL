"""Tenant/user/policy-scoped query execution history store (Feature #7 / F11.15)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from backend.auth import compute_policy_hash
from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    HistoryClearResponseDTO,
    HistoryViewDTO,
    ScopedHistoryItemDTO,
)
from backend.observability import mask_sensitive


class _HistoryRecord:
    __slots__ = (
        "connection_id",
        "executed_at",
        "expires_at",
        "plan_hash",
        "policy_hash",
        "question",
        "request_id",
        "tenant_id",
        "user_id",
    )

    def __init__(
        self,
        *,
        request_id: str,
        tenant_id: str,
        user_id: str,
        question: str,
        connection_id: str,
        plan_hash: str,
        policy_hash: str,
        executed_at: datetime,
        expires_at: datetime,
    ) -> None:
        self.request_id = request_id
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.question = question
        self.connection_id = connection_id
        self.plan_hash = plan_hash
        self.policy_hash = policy_hash
        self.executed_at = executed_at
        self.expires_at = expires_at


class ScopedHistoryStore:
    """Thread-safe history store filtering strictly by tenant, user, policy hash, and TTL."""

    def __init__(
        self,
        *,
        ttl_days: int = 30,
        audit_sink: AuditSink | None = None,
    ) -> None:
        if ttl_days < 1:
            raise ValueError("ttl_days pozitif olmalıdır.")
        self._ttl = timedelta(days=ttl_days)
        self._audit = audit_sink
        self._lock = threading.Lock()
        self._items: list[_HistoryRecord] = []

    def record_execution(
        self,
        *,
        auth: AuthContext,
        request_id: str,
        question: str,
        connection_id: str,
        plan_hash: str,
        now: datetime | None = None,
    ) -> None:
        """Append an executed query entry bound to caller tenant, user, policy hash, and TTL."""
        ts = now or datetime.now(UTC)
        rec = _HistoryRecord(
            request_id=request_id,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            question=mask_sensitive(question),
            connection_id=connection_id,
            plan_hash=plan_hash,
            policy_hash=compute_policy_hash(auth),
            executed_at=ts,
            expires_at=ts + self._ttl,
        )
        with self._lock:
            self._items.append(rec)

    def list_history(
        self,
        auth: AuthContext,
        *,
        now: datetime | None = None,
    ) -> HistoryViewDTO:
        """Return only non-expired items owned by ``auth`` under the current policy hash."""
        ts = now or datetime.now(UTC)
        current_policy_hash = compute_policy_hash(auth)
        with self._lock:
            matched = [
                ScopedHistoryItemDTO(
                    request_id=rec.request_id,
                    tenant_id=rec.tenant_id,
                    user_id=rec.user_id,
                    question=mask_sensitive(rec.question),
                    connection_id=rec.connection_id,
                    plan_hash=rec.plan_hash,
                    executed_at=rec.executed_at,
                    expires_at=rec.expires_at,
                    is_expired=False,
                )
                for rec in self._items
                if (
                    rec.tenant_id == auth.tenant_id
                    and rec.user_id == auth.user_id
                    and rec.policy_hash == current_policy_hash
                    and ts < rec.expires_at
                )
            ]
        matched.reverse()
        return HistoryViewDTO(
            current_tenant_id=auth.tenant_id,
            current_user_id=auth.user_id,
            session_active=True,
            role_revoked=False,
            items=tuple(matched),
        )

    def clear_history(
        self,
        auth: AuthContext,
        *,
        request_id: str | None = None,
        now: datetime | None = None,
    ) -> HistoryClearResponseDTO:
        """Delete caller-owned history (all or single request_id) and emit distinct audit status."""
        ts = now or datetime.now(UTC)
        removed = 0
        with self._lock:
            kept: list[_HistoryRecord] = []
            for rec in self._items:
                is_owner = rec.tenant_id == auth.tenant_id and rec.user_id == auth.user_id
                target_match = request_id is None or rec.request_id == request_id
                if is_owner and target_match:
                    removed += 1
                else:
                    kept.append(rec)
            self._items = kept

        action_status = "deleted" if request_id is not None else "cleared"
        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="history",
                    status=action_status,
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={
                        "cleared_count": str(removed),
                        "scope": request_id or "all",
                    },
                )
            )
        return HistoryClearResponseDTO(cleared_count=removed, cleared_at=ts)


__all__ = ["ScopedHistoryStore"]
