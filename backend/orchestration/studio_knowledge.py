"""Tenant-scoped Knowledge Governance service with PII masking & SoD (Feature #5 / F11.07)."""

from __future__ import annotations

import contextlib
import hashlib
import re
import threading
from uuid import uuid4

from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    GovernanceStatus,
    KnowledgeDocItemDTO,
    KnowledgeViewDTO,
    SecurityViolation,
)
from backend.knowledge_base import DocumentLibrary, InMemoryKnowledgeBase
from backend.observability import mask_sensitive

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


def _resolve_kb_input(kb: object | None) -> InMemoryKnowledgeBase | None:
    return kb if isinstance(kb, InMemoryKnowledgeBase) else None


class KnowledgeConflictError(ConfigError):
    """Raised on invalid status transition or optimistic version mismatch."""


class _GovDoc:
    __slots__ = (
        "author_id",
        "content_hash",
        "doc_id",
        "revision",
        "source",
        "status",
        "summary",
        "tenant_id",
        "title",
        "version",
    )

    def __init__(
        self,
        *,
        doc_id: str,
        tenant_id: str,
        title: str,
        source: str,
        status: GovernanceStatus,
        version: int,
        revision: int,
        content_hash: str,
        author_id: str,
        summary: str,
    ) -> None:
        self.doc_id = doc_id
        self.tenant_id = tenant_id
        self.title = title
        self.source = source
        self.status: GovernanceStatus = status
        self.version = version
        self.revision = revision
        self.content_hash = content_hash
        self.author_id = author_id
        self.summary = summary


def _hash_doc(title: str, source: str, summary: str) -> str:
    return hashlib.sha256(f"{title}|{source}|{summary}".encode()).hexdigest()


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


class KnowledgeGovernanceService:
    """Draft -> review -> approved -> retired knowledge lifecycle with PII strip and SoD."""

    def __init__(
        self,
        *,
        knowledge_base: object | None = None,
        document_library: DocumentLibrary | None = None,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._kb = _resolve_kb_input(knowledge_base)
        self._library = document_library or DocumentLibrary()
        self._audit = audit_sink
        self._lock = threading.Lock()
        self._docs: dict[tuple[str, str], _GovDoc] = {}
        self._seeded_tenants: set[str] = set()

    def _ensure_seeded(self, tenant_id: str) -> None:
        if tenant_id in self._seeded_tenants:
            return
        self._seeded_tenants.add(tenant_id)
        if self._kb is None:
            return
        for rule in self._kb.rules:
            safe_title = mask_sensitive(rule.term)
            safe_summary = mask_sensitive(rule.definition)
            safe_source = mask_sensitive((rule.source or "knowledge-base").strip()) or "knowledge-base"
            status: GovernanceStatus = "approved" if rule.approved else "draft"
            self._docs[(tenant_id, rule.rule_id)] = _GovDoc(
                doc_id=rule.rule_id,
                tenant_id=tenant_id,
                title=safe_title,
                source=safe_source,
                status=status,
                version=1,
                revision=1,
                content_hash=_hash_doc(safe_title, safe_source, safe_summary),
                author_id="system-seed",
                summary=safe_summary,
            )

    def _to_dto(self, doc: _GovDoc) -> KnowledgeDocItemDTO:
        return KnowledgeDocItemDTO(
            doc_id=doc.doc_id,
            title=mask_sensitive(doc.title),
            source=mask_sensitive(doc.source),
            status=doc.status,
            version=doc.version,
            revision=doc.revision,
            content_hash=doc.content_hash,
            author_id=doc.author_id,
            summary=mask_sensitive(doc.summary),
            contains_raw_pii=False,
        )

    def _emit_audit(self, auth: AuthContext, doc_id: str, action: str, status: str) -> None:
        if self._audit is None:
            return
        self._audit.emit(
            AuditEvent(
                request_id=uuid4(),
                stage="knowledge_governance",
                status=f"{action}:{status}",
                user_id=auth.user_id,
                tenant_id=auth.tenant_id,
                details={"doc_id": doc_id, "action": action, "status": status},
            )
        )

    def list_documents(
        self,
        auth: AuthContext,
        *,
        status_filter: GovernanceStatus | None = None,
    ) -> KnowledgeViewDTO:
        """List tenant-scoped documents with PII stripped before wire."""
        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            docs = [
                self._to_dto(doc)
                for (tid, _did), doc in sorted(self._docs.items())
                if tid == auth.tenant_id and (status_filter is None or doc.status == status_filter)
            ]
        can_approve = bool({r.lower() for r in auth.roles} & _APPROVER_ROLES)
        return KnowledgeViewDTO(
            current_user_id=auth.user_id,
            can_approve=can_approve,
            documents=tuple(docs),
        )

    def create_draft(
        self,
        auth: AuthContext,
        *,
        doc_id: str,
        title: str,
        source: str,
        summary: str,
    ) -> KnowledgeDocItemDTO:
        """Create a tenant-owned draft knowledge document; blocks secrets and masks PII."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & {"analyst", "steward", "approver", "operator", "admin"}):
            raise AuthorizationError("Bilgi tabanı taslağı oluşturma yetkiniz yok.")

        clean_doc_id = doc_id.strip()
        if not clean_doc_id:
            raise SecurityViolation("Belge kimliği boş olamaz.")

        combined = f"{clean_doc_id}\n{title}\n{source}\n{summary}"
        if _has_secret_marker(combined):
            raise SecurityViolation("Bilgi tabanı içeriği bağlantı dizesi veya gizli anahtar içeremez.")
        if mask_sensitive(clean_doc_id) != clean_doc_id:
            raise SecurityViolation("Belge kimliği kişisel veri veya gizli bilgi içeremez.")

        clean_title = mask_sensitive(title.strip())
        clean_summary = mask_sensitive(summary.strip())
        clean_source = mask_sensitive(source.strip()) or "kurumsal-sozluk"

        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            key = (auth.tenant_id, clean_doc_id)
            if key in self._docs:
                raise KnowledgeConflictError(f"Bilgi belgesi zaten mevcut: {clean_doc_id}")
            doc = _GovDoc(
                doc_id=clean_doc_id,
                tenant_id=auth.tenant_id,
                title=clean_title,
                source=clean_source,
                status="draft",
                version=1,
                revision=1,
                content_hash=_hash_doc(clean_title, clean_source, clean_summary),
                author_id=auth.user_id,
                summary=clean_summary,
            )
            self._docs[key] = doc

        self._emit_audit(auth, doc.doc_id, "create", "draft")
        return self._to_dto(doc)

    def transition(
        self,
        auth: AuthContext,
        *,
        doc_id: str,
        action: str,
        expected_version: int,
    ) -> KnowledgeDocItemDTO:
        """Transition document status enforcing SoD (no self-approval), roles, and version lock."""
        roles_lower = {r.lower() for r in auth.roles}
        with self._lock:
            self._ensure_seeded(auth.tenant_id)
            key = (auth.tenant_id, doc_id)
            doc = self._docs.get(key)
            if doc is None:
                raise AuthorizationError(f"Bilgi belgesi bulunamadı veya yetkisiz: {doc_id}")

            if action == "submit":
                if doc.revision != expected_version and doc.version != expected_version:
                    raise KnowledgeConflictError("Sürüm çakışması: belge güncel değil.")
                if doc.status != "draft":
                    raise KnowledgeConflictError("Yalnızca taslak belgeler incelemeye gönderilebilir.")
                doc.status = "review"
                doc.version += 1
                doc.revision += 1
            elif action == "approve":
                if not (roles_lower & _APPROVER_ROLES):
                    raise AuthorizationError("Bilgi belgesini onaylamak için yetkili rol gereklidir.")
                if doc.author_id == auth.user_id:
                    raise AuthorizationError("Kendi oluşturduğunuz bilgi belgesini onaylayamazsınız (SoD).")
                if doc.revision != expected_version and doc.version != expected_version:
                    raise KnowledgeConflictError("Sürüm çakışması: onay için beklenen sürüm güncel değil.")
                if doc.status != "review":
                    raise KnowledgeConflictError("Yalnızca incelemede (review) olan belgeler onaylanabilir.")
                doc.status = "approved"
                doc.version += 1
                doc.revision += 1
                self._library.ingest(
                    doc_id=doc.doc_id,
                    tenant_id=auth.tenant_id,
                    title=doc.title,
                    content=doc.summary,
                    source=doc.source,
                    version=doc.version,
                    approved=True,
                )
            elif action == "retire":
                if not (roles_lower & _APPROVER_ROLES):
                    raise AuthorizationError("Bilgi belgesini emekliye ayırmak için yetkili rol gereklidir.")
                if doc.revision != expected_version and doc.version != expected_version:
                    raise KnowledgeConflictError("Sürüm çakışması: belge güncel değil.")
                if doc.status not in ("approved", "review"):
                    raise KnowledgeConflictError(
                        "Yalnızca onaylı veya incelemedeki belgeler emekliye ayrılabilir."
                    )
                doc.status = "retired"
                doc.version += 1
                doc.revision += 1
                with contextlib.suppress(AuthorizationError):
                    self._library.invalidate(auth.tenant_id, doc.doc_id)
            elif action == "reject":
                if not (roles_lower & _APPROVER_ROLES):
                    raise AuthorizationError("Bilgi belgesini reddetmek için yetkili rol gereklidir.")
                if doc.revision != expected_version and doc.version != expected_version:
                    raise KnowledgeConflictError("Sürüm çakışması: belge güncel değil.")
                if doc.status != "review":
                    raise KnowledgeConflictError("Yalnızca incelemede olan belgeler reddedilebilir.")
                doc.status = "draft"
                doc.version += 1
                doc.revision += 1
            else:
                raise KnowledgeConflictError(f"Desteklenmeyen geçiş eylemi: {action}")

            dto = self._to_dto(doc)

        self._emit_audit(auth, doc_id, action, dto.status)
        return dto


__all__ = ["KnowledgeConflictError", "KnowledgeGovernanceService"]
