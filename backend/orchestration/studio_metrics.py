"""Tenant-scoped Metrics Catalog governance & DAG/lineage service (Feature #5 / F11.08)."""

from __future__ import annotations

import re
import threading
from datetime import UTC, datetime
from uuid import uuid4

from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    GovernanceStatus,
    MetricItemDTO,
    MetricViewDTO,
    ScopedSchemaRef,
    SecurityViolation,
)
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.observability import mask_sensitive
from backend.orchestration.schema_cache import TenantSchemaCache
from backend.orchestration.studio_connections import StudioConnectionService
from backend.semantic_layer import (
    ApprovalStatus,
    MetricVersion,
    build_metric_dag,
    build_metric_lineage,
    compute_metric_source_hash,
)

_APPROVER_ROLES = frozenset({"admin", "approver", "steward"})
_SECRET_MARKERS = (
    "postgresql://",
    "postgres://",
    "password=",
    "passwd=",
    "pwd=",
    "api_key=",
    "secret=",
    "token=",
    "bearer ",
)
_CREDENTIAL_URL_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:\S+@", re.IGNORECASE)
_KEY_VAL_SECRET_RE = re.compile(r"(?i)\b(?:password|passwd|pwd|api[_-]?key|secret|token)\s*[:=]\s*\S+")
_BEARER_RE = re.compile(r"(?i)\bbearer\s+\S+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")
_PREFIXED_TOKEN_RE = re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp])[-_][A-Za-z0-9_-]{10,}\b", re.IGNORECASE)
_EMAIL_PII_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_IBAN_PII_RE = re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)
_PHONE_PII_RE = re.compile(
    r"(?:^|[\s'\"(,:=/*])(?:\+90\s?|0\s?)5\d{2}(?:[\s-]?\d{3})(?:[\s-]?\d{2}){2}\b"
    r"|\b5\d{2}(?:[\s-]\d{3})(?:[\s-]\d{2}){2}\b"
)


def _has_secret_marker(text: str) -> bool:
    low = text.lower()
    if any(marker in low for marker in _SECRET_MARKERS):
        return True
    return bool(
        _CREDENTIAL_URL_RE.search(text)
        or _KEY_VAL_SECRET_RE.search(text)
        or _BEARER_RE.search(text)
        or _JWT_RE.search(text)
        or _PREFIXED_TOKEN_RE.search(text)
    )


def _has_non_numeric_pii(text: str) -> bool:
    return bool(_EMAIL_PII_RE.search(text) or _IBAN_PII_RE.search(text) or _PHONE_PII_RE.search(text))


class MetricCatalogConflictError(ConfigError):
    """Raised on invalid metric activation state or optimistic version mismatch."""


class _MetricEntry:
    __slots__ = (
        "active",
        "author_id",
        "base_table",
        "dependencies",
        "formula_text",
        "grain",
        "lineage_sources",
        "metric_id",
        "name",
        "previous_version_formula",
        "status",
        "tenant_id",
        "unit",
        "version",
    )

    def __init__(
        self,
        *,
        metric_id: str,
        tenant_id: str,
        name: str,
        version: int,
        status: GovernanceStatus,
        formula_text: str,
        previous_version_formula: str | None,
        base_table: str,
        grain: tuple[str, ...],
        unit: str,
        lineage_sources: tuple[str, ...],
        dependencies: tuple[str, ...],
        active: bool,
        author_id: str,
    ) -> None:
        self.metric_id = metric_id
        self.tenant_id = tenant_id
        self.name = name
        self.version = version
        self.status: GovernanceStatus = status
        self.formula_text = formula_text
        self.previous_version_formula = previous_version_formula
        self.base_table = base_table
        self.grain = grain
        self.unit = unit
        self.lineage_sources = lineage_sources
        self.dependencies = dependencies
        self.active = active
        self.author_id = author_id


def _split_source_pair(src: str, fallback_table: str) -> tuple[str, str]:
    cleaned = src.strip()
    if "." in cleaned:
        tbl_part, col_part = cleaned.rsplit(".", 1)
        return tbl_part, col_part
    return fallback_table, cleaned


def _to_metric_version(entry: _MetricEntry) -> MetricVersion:
    status_map = {
        "draft": ApprovalStatus.DRAFT,
        "review": ApprovalStatus.REVIEW,
        "approved": ApprovalStatus.APPROVED,
        "retired": ApprovalStatus.RETIRED,
    }
    grain = entry.grain or (entry.base_table,)
    source_hash = compute_metric_source_hash(
        tenant_id=entry.tenant_id,
        metric_id=entry.metric_id,
        version=entry.version,
        formula=entry.formula_text,
        base_table=entry.base_table,
        grain=grain,
        unit=entry.unit,
        filters=(),
    )
    return MetricVersion(
        tenant_id=entry.tenant_id,
        metric_id=entry.metric_id,
        version=entry.version,
        name=entry.name,
        formula=entry.formula_text,
        base_table=entry.base_table,
        grain=grain,
        unit=entry.unit,
        dependencies=entry.dependencies,
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        approval_status=status_map[entry.status],
        source_hash=source_hash,
    )


class MetricsCatalogService:
    """Manages versioned metrics catalog, DAG cycle checks, scoped lineage, and activation."""

    def __init__(
        self,
        *,
        knowledge_base: object | None = None,
        connections: StudioConnectionService | None = None,
        schema_cache: TenantSchemaCache | None = None,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._kb = knowledge_base if isinstance(knowledge_base, InMemoryKnowledgeBase) else None
        self._connections = connections
        self._schema_cache = schema_cache
        self._audit = audit_sink
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str], list[_MetricEntry]] = {}
        self._seeded_tenants: set[str] = set()

    def _ensure_seeded(self, tenant_id: str) -> None:
        if tenant_id in self._seeded_tenants:
            return
        self._seeded_tenants.add(tenant_id)
        if self._kb is None:
            return
        for metric in self._kb.metrics:
            sources = (f"{metric.base_table}.total_amount", f"{metric.base_table}.return_amount")
            entry = _MetricEntry(
                metric_id=metric.metric_id,
                tenant_id=tenant_id,
                name=metric.name,
                version=metric.version,
                status="approved",
                formula_text=metric.expression,
                previous_version_formula=None,
                base_table=metric.base_table,
                grain=(metric.base_table,),
                unit="TRY",
                lineage_sources=sources,
                dependencies=(),
                active=True,
                author_id="system-seed",
            )
            self._entries[(tenant_id, metric.metric_id)] = [entry]

    def _redact_sources(
        self,
        auth: AuthContext,
        entry: _MetricEntry,
        scoped: ScopedSchemaRef | None,
    ) -> tuple[str, ...]:
        if scoped is not None:
            mv = _to_metric_version(entry)
            pairs = tuple(_split_source_pair(src, entry.base_table) for src in entry.lineage_sources)
            graph = build_metric_lineage(mv, source_columns=pairs, scoped=scoped)
            return tuple(n.label for n in graph.nodes if n.kind == "column")

        allowed_tables = {t.lower() for t in auth.allowed_tables}
        denied_cols = {c.lower() for c in auth.denied_columns}
        visible: list[str] = []
        for src in entry.lineage_sources:
            low = src.strip().lower()
            if not low:
                continue
            if "." in low:
                tbl, col = low.rsplit(".", 1)
                base_tbl = tbl.rsplit(".", 1)[-1]
                if base_tbl not in allowed_tables:
                    continue
                if low in denied_cols or f"{base_tbl}.{col}" in denied_cols or col in denied_cols:
                    continue
            else:
                if (
                    low not in allowed_tables
                    or low in denied_cols
                    or f"{entry.base_table.lower()}.{low}" in denied_cols
                    or any(d.endswith(f".{low}") for d in denied_cols)
                ):
                    continue
            visible.append(mask_sensitive(src))
        return tuple(visible)

    def _resolve_optional_scoped(self, auth: AuthContext) -> ScopedSchemaRef | None:
        if self._connections is None:
            return None
        try:
            view = self._connections.list_connections(auth)
            if view.active_connection_id:
                _, _, _, scoped = self._connections.resolve_scoped_schema(auth, view.active_connection_id)
                return scoped
        except Exception:
            return None
        return None

    def _to_dto(
        self,
        auth: AuthContext,
        entry: _MetricEntry,
        scoped: ScopedSchemaRef | None,
    ) -> MetricItemDTO:
        return MetricItemDTO(
            metric_id=entry.metric_id,
            name=mask_sensitive(entry.name),
            version=entry.version,
            status=entry.status,
            formula_text=entry.formula_text,
            previous_version_formula=entry.previous_version_formula,
            grain=tuple(mask_sensitive(g) for g in entry.grain),
            lineage_sources=self._redact_sources(auth, entry, scoped),
            active=entry.active,
        )

    def _latest_versions_for_tenant(self, tenant_id: str) -> list[MetricVersion]:
        versions_out: list[MetricVersion] = []
        for (tid, _mid), versions in sorted(self._entries.items()):
            if tid != tenant_id or not versions:
                continue
            versions_out.append(_to_metric_version(versions[-1]))
        return versions_out

    def list_metrics(self, auth: AuthContext) -> MetricViewDTO:
        """Return metrics catalog for ``auth.tenant_id`` with RBAC-redacted lineage."""
        scoped = self._resolve_optional_scoped(auth)
        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            items: list[MetricItemDTO] = []
            for (tid, _mid), versions in sorted(self._entries.items()):
                if tid != auth.tenant_id or not versions:
                    continue
                chosen = next((v for v in reversed(versions) if v.active), versions[-1])
                items.append(self._to_dto(auth, chosen, scoped))
        can_activate = bool({r.lower() for r in auth.roles} & _APPROVER_ROLES)
        return MetricViewDTO(can_activate_metric=can_activate, metrics=tuple(items))

    def create_metric(
        self,
        auth: AuthContext,
        *,
        metric_id: str,
        name: str,
        formula_text: str,
        grain: tuple[str, ...] = (),
        lineage_sources: tuple[str, ...] = (),
        dependencies: tuple[str, ...] = (),
        status: GovernanceStatus = "draft",
    ) -> MetricItemDTO:
        """Register a metric version after validating acyclic dependency DAG."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & {"analyst", "steward", "approver", "operator", "admin"}):
            raise AuthorizationError("Metrik kataloğu oluşturma yetkiniz yok.")
        if status not in ("draft", "review") and not (roles_lower & _APPROVER_ROLES):
            raise AuthorizationError(
                "Onaylı veya emekli metrik sürümü oluşturmak için yönetici veya sorumlu rolü gereklidir."
            )

        clean_metric_id = metric_id.strip()
        if not clean_metric_id:
            raise ValueError("Metrik kimliği boş olamaz.")

        combined = "\n".join((clean_metric_id, name, formula_text, *grain, *lineage_sources))
        if _has_secret_marker(combined):
            raise SecurityViolation("Metrik tanımı bağlantı dizesi veya gizli anahtar içeremez.")
        if _has_non_numeric_pii(formula_text):
            raise SecurityViolation("Metrik formülü kişisel veri (e-posta, telefon, IBAN) içeremez.")
        if mask_sensitive(clean_metric_id) != clean_metric_id:
            raise SecurityViolation("Metrik kimliği kişisel veri veya gizli bilgi içeremez.")
        if clean_metric_id in dependencies:
            raise ValueError(f"Döngüsel metrik bağımlılığı tespit edildi: {clean_metric_id}")

        clean_name = mask_sensitive(name.strip())
        clean_grain = tuple(mask_sensitive(g.strip()) for g in grain if g.strip())

        scoped = self._resolve_optional_scoped(auth)
        base_tbl = (
            lineage_sources[0].split(".", 1)[0]
            if lineage_sources and "." in lineage_sources[0]
            else (clean_grain[0] if clean_grain else "sales")
        )
        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            key = (auth.tenant_id, clean_metric_id)
            versions = self._entries.setdefault(key, [])
            next_ver = (versions[-1].version + 1) if versions else 1
            prev_formula = versions[-1].formula_text if versions else None
            entry = _MetricEntry(
                metric_id=clean_metric_id,
                tenant_id=auth.tenant_id,
                name=clean_name,
                version=next_ver,
                status=status,
                formula_text=formula_text.strip(),
                previous_version_formula=prev_formula,
                base_table=base_tbl,
                grain=clean_grain or (base_tbl,),
                unit="TRY",
                lineage_sources=lineage_sources,
                dependencies=dependencies,
                active=False,
                author_id=auth.user_id,
            )
            versions.append(entry)
            try:
                build_metric_dag(self._latest_versions_for_tenant(auth.tenant_id))
            except ConfigError as exc:
                versions.pop()
                if not versions:
                    self._entries.pop(key, None)
                raise ValueError(str(exc)) from exc
            dto = self._to_dto(auth, entry, scoped)

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="metrics_catalog",
                    status=f"create:{status}",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"metric_id": clean_metric_id, "version": str(dto.version)},
                )
            )
        return dto

    def activate_metric(
        self,
        auth: AuthContext,
        *,
        metric_id: str,
        expected_version: int,
    ) -> MetricItemDTO:
        """Activate an ``approved`` metric version after role, SoD, status, and DAG checks."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _APPROVER_ROLES):
            raise AuthorizationError("Metrik etkinleştirmek için yönetici veya sorumlu rolü gereklidir.")

        clean_metric_id = metric_id.strip()
        scoped = self._resolve_optional_scoped(auth)
        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            versions = self._entries.get((auth.tenant_id, clean_metric_id))
            if not versions:
                raise AuthorizationError(f"Metrik bulunamadı veya yetkisiz: {clean_metric_id}")
            target = next((v for v in versions if v.version == expected_version), None)
            if target is None:
                raise MetricCatalogConflictError("Metrik sürüm çakışması: beklenen sürüm bulunamadı.")
            if target.author_id == auth.user_id:
                raise AuthorizationError(
                    "Kendi oluşturduğunuz metriği etkinleştiremezsiniz (görev ayrılığı)."
                )
            if target.status != "approved":
                raise MetricCatalogConflictError(
                    f"Yalnızca onaylı (approved) metrikler etkinleştirilebilir (mevcut: {target.status})."
                )
            build_metric_dag(self._latest_versions_for_tenant(auth.tenant_id))
            for v in versions:
                v.active = v.version == expected_version
            dto = self._to_dto(auth, target, scoped)

        if self._schema_cache is not None:
            self._schema_cache.invalidate_tenant(auth.tenant_id)
        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="metrics_catalog",
                    status="activated",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"metric_id": clean_metric_id, "version": str(expected_version)},
                )
            )
        return dto


__all__ = ["MetricCatalogConflictError", "MetricsCatalogService"]
