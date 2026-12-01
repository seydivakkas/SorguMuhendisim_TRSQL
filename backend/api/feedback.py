"""Authenticated tenant-scoped user feedback & correction review queue with PII masking (V2/F7.07)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from backend.core import AuthContext, AuthorizationError, Contract, SecurityViolation
from backend.observability import mask_sensitive

FeedbackKind = Literal["correction", "bug_report", "thumbs_up", "thumbs_down"]
ReviewStatus = Literal["queued", "approved", "rejected"]

_SECRET_LEAK_MARKERS = ("postgresql://", "postgres://", "password=", "pwd=", "sk-", "bearer ")


class FeedbackRecord(Contract):
    """PII-masked, tenant-owned human review queue entry (never auto-trains weights)."""

    feedback_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    kind: FeedbackKind
    reason: str = Field(min_length=1, max_length=2000)
    corrected_sql_hint: str | None = Field(default=None, max_length=4000)
    review_status: ReviewStatus = "queued"
    pii_masked: bool = True
    auto_training_enabled: Literal[False] = False
    created_at: datetime


class FeedbackCreateBody(BaseModel):
    request_id: str = Field(min_length=1, max_length=128)
    kind: FeedbackKind = "correction"
    reason: str = Field(min_length=1, max_length=2000)
    corrected_sql_hint: str | None = Field(default=None, max_length=4000)


class FeedbackReviewQueue:
    """Thread-safe tenant-isolated review queue blocking cross-tenant & gold/secret leaks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[FeedbackRecord] = []

    def submit(
        self,
        *,
        auth: AuthContext,
        request_id: str,
        request_owner_tenant_id: str,
        request_owner_user_id: str,
        kind: FeedbackKind,
        reason: str,
        corrected_sql_hint: str | None = None,
        now: datetime | None = None,
    ) -> FeedbackRecord:
        """Validate ownership, mask PII, reject secret/credential leaks, and enqueue."""
        if request_owner_tenant_id != auth.tenant_id or request_owner_user_id != auth.user_id:
            raise AuthorizationError(
                "Başka bir kiracıya veya kullanıcıya ait istek için geri bildirim verilemez."
            )

        combined = f"{reason}\n{corrected_sql_hint or ''}".lower()
        if any(marker in combined for marker in _SECRET_LEAK_MARKERS):
            raise SecurityViolation(
                "Geri bildirim metni bağlantı dizesi, parola veya gizli anahtar içeremez."
            )

        masked_reason = mask_sensitive(reason.strip())
        masked_hint = mask_sensitive(corrected_sql_hint.strip()) if corrected_sql_hint else None
        ts = now or datetime.now(UTC)

        record = FeedbackRecord(
            feedback_id=f"fb-{uuid4().hex[:12]}",
            request_id=request_id.strip(),
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            kind=kind,
            reason=masked_reason,
            corrected_sql_hint=masked_hint,
            review_status="queued",
            pii_masked=True,
            auto_training_enabled=False,
            created_at=ts,
        )
        with self._lock:
            self._records.append(record)
        return record

    def list_for_tenant(self, auth: AuthContext) -> tuple[FeedbackRecord, ...]:
        """Return only queued records owned by ``auth.tenant_id``."""
        with self._lock:
            return tuple(r for r in self._records if r.tenant_id == auth.tenant_id)


def create_feedback_router(
    queue: FeedbackReviewQueue,
    *,
    authenticate: object,
    auth_dependency: Callable[..., AuthContext] | None = None,
) -> APIRouter:
    """Create authenticated feedback review routes scoped to caller tenant.

    ``auth_dependency`` lets the main app share its throttled authentication.
    """
    router = APIRouter(prefix="/v1/feedback", tags=["feedback"])

    def _current_auth(authorization: str | None = Header(default=None)) -> AuthContext:
        auth_fn = getattr(authenticate, "authenticate", None)
        token: str | None = None
        if authorization and authorization[:7].lower() == "bearer ":
            token = authorization[7:].strip() or None
        if callable(auth_fn) and token is not None:
            try:
                ctx = auth_fn(token)
            except AuthorizationError as exc:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
            if isinstance(ctx, AuthContext):
                return ctx
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kimlik doğrulama gerekiyor.",
        )

    auth_dep: Callable[..., object] = auth_dependency or _current_auth

    @router.post("", response_model=FeedbackRecord)
    def submit_feedback(
        body: FeedbackCreateBody,
        auth: AuthContext = Depends(auth_dep),
    ) -> FeedbackRecord:
        try:
            return queue.submit(
                auth=auth,
                request_id=body.request_id,
                request_owner_tenant_id=auth.tenant_id,
                request_owner_user_id=auth.user_id,
                kind=body.kind,
                reason=body.reason,
                corrected_sql_hint=body.corrected_sql_hint,
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    @router.get("", response_model=tuple[FeedbackRecord, ...])
    def list_feedback(auth: AuthContext = Depends(auth_dep)) -> tuple[FeedbackRecord, ...]:
        return queue.list_for_tenant(auth)

    return router


__all__ = [
    "FeedbackCreateBody",
    "FeedbackKind",
    "FeedbackRecord",
    "FeedbackReviewQueue",
    "ReviewStatus",
    "create_feedback_router",
]
