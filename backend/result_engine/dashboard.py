"""Versioned saveable dashboards with owner versioning & refresh-time reauthorization (V2/F9.09)."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Literal

from pydantic import Field

from backend.core import AuthContext, AuthorizationError, ConfigError, Contract


def _auth_policy_digest(auth: AuthContext) -> str:
    payload = "|".join(
        (
            auth.tenant_id,
            auth.user_id,
            ",".join(sorted(r.lower() for r in auth.roles)),
            ",".join(sorted(t.lower() for t in auth.allowed_tables)),
            ",".join(sorted(c.lower() for c in auth.denied_columns)),
            str(auth.max_rows),
        )
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class DashboardWidgetRef(Contract):
    """Saved analytical widget reference without storing cached unauthorized rows."""

    widget_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    query_reference: str = Field(min_length=1)
    chart_kind: Literal["bar", "line", "pie", "table", "kpi"] = "table"
    metric_versions: tuple[str, ...] = ()


class DashboardDefinition(Contract):
    """Tenant/owner-bound versioned dashboard definition."""

    dashboard_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    owner_user_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    version: int = Field(ge=1)
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    allowed_roles: frozenset[str] = frozenset()
    widgets: tuple[DashboardWidgetRef, ...] = Field(min_length=1)
    updated_at: datetime


class DashboardRefreshResult(Contract):
    """Authorized refresh plan requiring fresh L6->L7 execution per widget."""

    dashboard_id: str
    version: int
    widget_ids: tuple[str, ...]
    refreshed_at: datetime
    requires_l6_l7_per_widget: Literal[True] = True


class DashboardConflictError(ConfigError):
    """Raised on optimistic concurrency version mismatch while saving a dashboard."""


class DashboardStore:
    """Thread-safe dashboard registry closing access immediately on role revocation or drift."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dashboards: dict[str, DashboardDefinition] = {}

    def save_or_update(
        self,
        *,
        auth: AuthContext,
        scope_hash: str,
        dashboard_id: str,
        title: str,
        widgets: Sequence[DashboardWidgetRef],
        allowed_roles: Iterable[str] = (),
        expected_version: int | None = None,
        now: datetime | None = None,
    ) -> DashboardDefinition:
        """Create or update a dashboard owned by ``auth`` with monotonic version increment."""
        if not widgets:
            raise ValueError("Dashboard en az bir bileşen (widget) içermelidir.")
        roles_norm = frozenset(r.strip().lower() for r in allowed_roles if r.strip())
        caller_roles = {r.lower() for r in auth.roles}
        if roles_norm and not (caller_roles & roles_norm):
            raise AuthorizationError("Kullanıcı rolü hedef dashboard erişim rolleriyle uyuşmuyor.")

        ts = now or datetime.now(UTC)
        policy_hash = _auth_policy_digest(auth)

        with self._lock:
            existing = self._dashboards.get(dashboard_id)
            if existing is None:
                if expected_version not in (None, 0):
                    raise DashboardConflictError("Dashboard henüz mevcut değil.")
                next_ver = 1
            else:
                if existing.tenant_id != auth.tenant_id or existing.owner_user_id != auth.user_id:
                    raise AuthorizationError(
                        "Başka bir kullanıcıya veya kiracıya ait dashboard güncellenemez."
                    )
                if expected_version is not None and existing.version != expected_version:
                    raise DashboardConflictError(
                        f"Dashboard sürüm çakışması: beklenen={expected_version}, mevcut={existing.version}"
                    )
                next_ver = existing.version + 1

            saved = DashboardDefinition(
                dashboard_id=dashboard_id,
                tenant_id=auth.tenant_id,
                owner_user_id=auth.user_id,
                title=title.strip(),
                version=next_ver,
                policy_hash=policy_hash,
                scope_hash=scope_hash,
                allowed_roles=roles_norm,
                widgets=tuple(widgets),
                updated_at=ts,
            )
            self._dashboards[dashboard_id] = saved
            return saved

    def get_definition(self, dashboard_id: str) -> DashboardDefinition | None:
        """Return stored dashboard metadata without exposing unauthorized caller access."""
        with self._lock:
            return self._dashboards.get(dashboard_id)

    def refresh(
        self,
        *,
        dashboard_id: str,
        auth: AuthContext,
        scope_hash: str,
        now: datetime | None = None,
    ) -> DashboardRefreshResult:
        """Re-authorize caller tenant, owner, roles, and active policy/scope before refreshing widgets."""
        current_policy_hash = _auth_policy_digest(auth)
        caller_roles = {r.lower() for r in auth.roles}

        with self._lock:
            dash = self._dashboards.get(dashboard_id)
            if dash is None:
                raise AuthorizationError("Dashboard bulunamadı veya erişim yetkiniz yok.")
            if dash.tenant_id != auth.tenant_id or dash.owner_user_id != auth.user_id:
                raise AuthorizationError("Başka bir kullanıcıya veya kiracıya ait dashboard yenilenemez.")
            if dash.allowed_roles and not (caller_roles & dash.allowed_roles):
                raise AuthorizationError(
                    "Rol iptali veya yetki değişimi nedeniyle kaydedilen dashboard erişimi kapatıldı."
                )
            if dash.policy_hash != current_policy_hash or dash.scope_hash != scope_hash:
                raise AuthorizationError(
                    "Aktif politika veya şema kapsamı değiştiği için "
                    "eski dashboard sonuçlarına erişim kapatıldı."
                )

            return DashboardRefreshResult(
                dashboard_id=dash.dashboard_id,
                version=dash.version,
                widget_ids=tuple(w.widget_id for w in dash.widgets),
                refreshed_at=now or datetime.now(UTC),
                requires_l6_l7_per_widget=True,
            )


__all__ = [
    "DashboardConflictError",
    "DashboardDefinition",
    "DashboardRefreshResult",
    "DashboardStore",
    "DashboardWidgetRef",
]
