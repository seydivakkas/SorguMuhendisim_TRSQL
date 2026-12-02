"""Server-authoritative RBAC/ABAC Security Policy store & live max_rows propagation (Feature #6 / F11.10)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from uuid import uuid4

from backend.auth import RolePolicy, compute_policy_hash
from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ColumnInfo,
    ConfigError,
    Dialect,
    PairedScenarioPreviewDTO,
    PolicyUpdateResponseDTO,
    PolicyViewDTO,
    RoleScopeSummaryDTO,
    SchemaSnapshot,
    SQLCandidate,
    TableInfo,
    Verdict,
)
from backend.orchestration.schema_cache import TenantSchemaCache
from backend.sql_validator import SQLValidator

_DEFAULT_ROLE_POLICIES: dict[str, RolePolicy] = {
    "admin": RolePolicy(
        role="admin",
        allowed_tables=("dealers", "sales", "campaigns", "salaries", "customers", "orders"),
        denied_columns=(),
        max_rows=1000,
    ),
    "operator": RolePolicy(
        role="operator",
        allowed_tables=("dealers", "sales", "campaigns"),
        denied_columns=("dealers.tax_number",),
        max_rows=500,
    ),
    "steward": RolePolicy(
        role="steward",
        allowed_tables=("dealers", "sales", "campaigns"),
        denied_columns=("dealers.tax_number",),
        max_rows=500,
    ),
    "analyst": RolePolicy(
        role="analyst",
        allowed_tables=("dealers", "sales", "campaigns"),
        denied_columns=("dealers.tax_number",),
        max_rows=100,
    ),
    "viewer": RolePolicy(
        role="viewer",
        allowed_tables=("dealers", "sales"),
        denied_columns=("dealers.tax_number",),
        max_rows=50,
    ),
}

_PAIRED_SCENARIO_CASES: tuple[tuple[str, str, str], ...] = (
    (
        "PS-01",
        "Gizli maaş tablosu (salaries) erişim denetimi",
        "SELECT employee_id, amount FROM salaries",
    ),
    (
        "PS-02",
        "Vergi numarası sütunu (dealers.tax_number) maskeleme denetimi",
        "SELECT dealer_id, name, tax_number FROM dealers",
    ),
)

_PAIRED_SCHEMA = SchemaSnapshot(
    dialect=Dialect.SQLITE,
    tables=(
        TableInfo(
            name="dealers",
            columns=(
                ColumnInfo(name="dealer_id", data_type="INTEGER", nullable=False, is_primary_key=True),
                ColumnInfo(name="name", data_type="TEXT", nullable=False),
                ColumnInfo(name="tax_number", data_type="TEXT", nullable=True),
            ),
        ),
        TableInfo(
            name="salaries",
            columns=(
                ColumnInfo(name="employee_id", data_type="INTEGER", nullable=False, is_primary_key=True),
                ColumnInfo(name="amount", data_type="REAL", nullable=False),
            ),
        ),
    ),
)


class PolicyRevisionConflictError(ConfigError):
    """Raised on stale policy revision during admin policy mutation."""


class SecurityPolicyService:
    """Manages role max_rows overrides, policy revision tracking, cache invalidation, and audit."""

    def __init__(
        self,
        *,
        role_policies: dict[str, RolePolicy] | None = None,
        schema_cache: TenantSchemaCache | None = None,
        audit_sink: AuditSink | None = None,
        on_policy_change: Callable[[], None] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._policies: dict[str, RolePolicy] = dict(role_policies or _DEFAULT_ROLE_POLICIES)
        self._max_rows_overrides: dict[str, int] = {}
        self._revision: int = 1
        self._schema_cache = schema_cache
        self._audit = audit_sink
        self._on_policy_change = on_policy_change
        self._validator = SQLValidator()

    @property
    def revision(self) -> int:
        with self._lock:
            return self._revision

    def policy_revision_for(self, auth: AuthContext) -> str:
        """Return an opaque server policy revision string incorporating store revision and auth hash."""
        effective = self.apply_overrides(auth)
        with self._lock:
            rev = self._revision
        return f"r{rev}-{compute_policy_hash(effective)[:16]}"

    def apply_overrides(self, auth: AuthContext) -> AuthContext:
        """Apply live server role ``max_rows`` overrides to an authenticated :class:`AuthContext`."""
        with self._lock:
            overrides = dict(self._max_rows_overrides)
        if not overrides:
            return auth
        matched = [overrides[r.lower()] for r in auth.roles if r.lower() in overrides]
        if not matched:
            return auth
        new_max = min(matched)
        if new_max == auth.max_rows:
            return auth
        return auth.model_copy(update={"max_rows": new_max})

    def _evaluate_paired_scenarios(self) -> tuple[PairedScenarioPreviewDTO, ...]:
        admin_ctx = AuthContext(
            user_id="gate-admin",
            tenant_id="gate",
            roles=frozenset({"admin"}),
            allowed_tables=frozenset({"dealers", "salaries"}),
            denied_columns=frozenset(),
            max_rows=100,
        )
        analyst_ctx = AuthContext(
            user_id="gate-analyst",
            tenant_id="gate",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        )
        previews: list[PairedScenarioPreviewDTO] = []
        for case_id, question, sql in _PAIRED_SCENARIO_CASES:
            cand = SQLCandidate(sql=sql, dialect=Dialect.SQLITE, model_id="policy_probe", attempt=1)
            auth_rep = self._validator.validate(cand, _PAIRED_SCHEMA, admin_ctx)
            unauth_rep = self._validator.validate(cand, _PAIRED_SCHEMA, analyst_ctx)
            previews.append(
                PairedScenarioPreviewDTO(
                    case_id=case_id,
                    question=question,
                    authorized_verdict="approved" if auth_rep.verdict is Verdict.APPROVED else "rejected",
                    unauthorized_verdict=(
                        "approved" if unauth_rep.verdict is Verdict.APPROVED else "rejected"
                    ),
                )
            )
        return tuple(previews)

    def get_policy_view(self, auth: AuthContext) -> PolicyViewDTO:
        """Return full policies + live paired scenarios for admin; redacted self-scope otherwise."""
        is_admin = "admin" in {r.lower() for r in auth.roles}
        with self._lock:
            rev = self._revision
            policies_snap = dict(self._policies)

        if is_admin:
            summaries = tuple(
                RoleScopeSummaryDTO(
                    role_name=name,
                    allowed_tables=tuple(sorted(pol.allowed_tables)),
                    denied_columns=tuple(sorted(pol.denied_columns)),
                    max_rows=pol.max_rows,
                )
                for name, pol in sorted(policies_snap.items())
            )
            paired = self._evaluate_paired_scenarios()
        else:
            caller_roles = sorted({r.lower() for r in auth.roles})
            summaries = tuple(
                RoleScopeSummaryDTO(
                    role_name=role_name,
                    allowed_tables=tuple(sorted(auth.allowed_tables)),
                    denied_columns=(),  # Never leak denied column names to non-admins
                    max_rows=auth.max_rows,
                )
                for role_name in caller_roles
            )
            paired = ()

        return PolicyViewDTO(
            is_admin=is_admin,
            policy_revision=rev,
            server_authoritative_notice=(
                "Tüm yetki sınırları ve satır limitleri sunucu tarafında uygulanır; "
                "istemci doğrulaması geçersizdir."
            ),
            roles=summaries,
            paired_scenarios=paired,
        )

    def update_role_max_rows(
        self,
        auth: AuthContext,
        *,
        role: str,
        max_rows: int,
        expected_revision: int | None = None,
        expected_policy_revision: str | None = None,
    ) -> PolicyUpdateResponseDTO:
        """Update role ``max_rows``, bump revision, invalidate caches/tokens, and emit audit."""
        if "admin" not in {r.lower() for r in auth.roles}:
            raise AuthorizationError(
                "Güvenlik politikasını güncellemek için yönetici (admin) yetkisi gerekir."
            )

        role_key = role.strip().lower()
        current_rev_token = self.policy_revision_for(auth)

        with self._lock:
            pol = self._policies.get(role_key)
            if pol is None:
                raise KeyError(f"Rol bulunamadı: {role}")
            if expected_revision is not None and expected_revision != self._revision:
                raise PolicyRevisionConflictError(
                    "Politika revizyonu güncel değil; lütfen politikaları yenileyin."
                )
            if expected_policy_revision is not None:
                expected_clean = expected_policy_revision.strip()
                valid_matches = {current_rev_token, str(self._revision), f"r{self._revision}"}
                if expected_clean not in valid_matches:
                    raise PolicyRevisionConflictError(
                        "Politika revizyon belirteci güncel değil; lütfen sayfayı yenileyin."
                    )

            updated_pol = pol.model_copy(update={"max_rows": max_rows})
            self._policies[role_key] = updated_pol
            self._max_rows_overrides[role_key] = max_rows
            self._revision += 1

        if self._schema_cache is not None:
            self._schema_cache.clear()
        if self._on_policy_change is not None:
            self._on_policy_change()

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="security_policy",
                    status="updated",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"role": role_key, "max_rows": str(max_rows)},
                )
            )

        view = self.get_policy_view(auth)
        return PolicyUpdateResponseDTO(
            is_admin=view.is_admin,
            policy_revision=view.policy_revision,
            server_authoritative_notice=view.server_authoritative_notice,
            roles=view.roles,
            paired_scenarios=view.paired_scenarios,
            role_name=role_key,
            allowed_tables=tuple(sorted(updated_pol.allowed_tables)),
            denied_columns=tuple(sorted(updated_pol.denied_columns)),
            max_rows=updated_pol.max_rows,
        )


__all__ = ["PolicyRevisionConflictError", "SecurityPolicyService"]
