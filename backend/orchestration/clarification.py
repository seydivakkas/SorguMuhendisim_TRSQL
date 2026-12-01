"""Guided clarification slots, TTL tokens, and RBAC-scoped option validation (V2/F7.05)."""

from __future__ import annotations

import secrets
import threading
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import Field

from backend.core import AuthContext, AuthorizationError, Contract, ScopedSchemaRef

ClarificationSlotKind = Literal["metric", "temporal", "dimension", "filter"]


class ClarificationOption(Contract):
    """Single bounded option shown to the user only when permitted by active RBAC scope."""

    option_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    slot_name: ClarificationSlotKind
    slot_value: str = Field(min_length=1)
    required_table: str | None = None
    required_column: str | None = None


class ClarificationState(Contract):
    """Server-owned guided clarification challenge with expiry and authorized options."""

    token_id: str = Field(min_length=1)
    session_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason_code: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    options: tuple[ClarificationOption, ...] = Field(min_length=1)
    expires_at: datetime
    resolved: bool = False
    selected_option_id: str | None = None
    resolved_plan_slots: dict[str, str] = Field(default_factory=dict)


def _is_option_authorized(opt: ClarificationOption, scoped: ScopedSchemaRef) -> bool:
    if opt.required_table is None:
        return True
    req_tbl = opt.required_table.strip().lower()
    table_obj = next(
        (
            t
            for t in scoped.tables
            if t.qualified_name.lower() == req_tbl or t.table_name.lower() == req_tbl.rsplit(".", 1)[-1]
        ),
        None,
    )
    if table_obj is None:
        return False
    if opt.required_column is None:
        return True
    req_col = opt.required_column.strip().lower()
    return any(c.name.lower() == req_col for c in table_obj.columns)


class ClarificationManager:
    """Thread-safe store issuing TTL-bound, RBAC-scoped clarification challenges."""

    def __init__(self, *, ttl_seconds: int = 300) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds pozitif olmalıdır.")
        self._ttl = timedelta(seconds=ttl_seconds)
        self._lock = threading.Lock()
        self._states: dict[str, ClarificationState] = {}

    def issue_clarification(
        self,
        *,
        auth: AuthContext,
        scoped: ScopedSchemaRef,
        session_id: str,
        reason_code: str,
        prompt: str,
        candidate_options: Sequence[ClarificationOption],
        existing_slots: Mapping[str, str] | None = None,
        now: datetime | None = None,
    ) -> ClarificationState:
        """Issue a scoped clarification state omitting any unauthorized table/column options."""
        if scoped.tenant_id != auth.tenant_id:
            raise AuthorizationError("Kiracı kapsamı netleştirme oturumuyla uyuşmuyor.")

        allowed_options = tuple(opt for opt in candidate_options if _is_option_authorized(opt, scoped))
        if not allowed_options:
            raise AuthorizationError("Kullanıcı yetki kapsamında seçilebilir netleştirme seçeneği yok.")

        ts = now or datetime.now(UTC)
        token_id = secrets.token_urlsafe(24)
        state = ClarificationState(
            token_id=token_id,
            session_id=session_id,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=scoped.connection_id,
            scope_hash=scoped.scope_hash,
            reason_code=reason_code,
            prompt=prompt,
            options=allowed_options,
            expires_at=ts + self._ttl,
            resolved=False,
            resolved_plan_slots=dict(existing_slots or {}),
        )
        with self._lock:
            self._states[token_id] = state
        return state

    def resolve_selection(
        self,
        *,
        token_id: str,
        option_id: str,
        auth: AuthContext,
        scoped: ScopedSchemaRef,
        now: datetime | None = None,
    ) -> ClarificationState:
        """Resolve an issued clarification challenge cleanly or reject tampering/expiry/RBAC drift."""
        ts = now or datetime.now(UTC)
        with self._lock:
            state = self._states.get(token_id)
            if state is None:
                raise AuthorizationError("Geçersiz veya bilinmeyen netleştirme belirteci.")
            if state.tenant_id != auth.tenant_id or state.user_id != auth.user_id:
                raise AuthorizationError("Netleştirme belirteci başka bir kullanıcı veya kiracıya ait.")
            if state.scope_hash != scoped.scope_hash or state.connection_id != scoped.connection_id:
                raise AuthorizationError("Yetki kapsamı değiştiği için netleştirme belirteci geçersiz.")
            if state.resolved:
                raise AuthorizationError("Bu netleştirme belirteci zaten kullanıldı.")
            if ts >= state.expires_at:
                raise AuthorizationError("Netleştirme belirtecinin süresi doldu.")

            selected = next((opt for opt in state.options if opt.option_id == option_id), None)
            if selected is None or not _is_option_authorized(selected, scoped):
                raise AuthorizationError("Seçilen netleştirme seçeneği geçersiz veya yetkisiz.")

            merged_slots = dict(state.resolved_plan_slots)
            merged_slots[selected.slot_name] = selected.slot_value
            updated = state.model_copy(
                update={
                    "resolved": True,
                    "selected_option_id": selected.option_id,
                    "resolved_plan_slots": merged_slots,
                }
            )
            self._states[token_id] = updated
            return updated


__all__ = [
    "ClarificationManager",
    "ClarificationOption",
    "ClarificationSlotKind",
    "ClarificationState",
]
