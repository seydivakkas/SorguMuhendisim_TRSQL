"""Enterprise RAG document management with provenance, approval, invalidation, and quarantine (V2/F4.12)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import Field

from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError
from backend.knowledge_base.trust import (
    TrustedKnowledgeItem,
    TrustEvidence,
    compute_knowledge_hash,
    verify_knowledge_item,
)


class KnowledgeDocument(Contract):
    """Versioned local enterprise document eligible for RAG after explicit approval."""

    doc_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    source: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    approved: bool = False
    active: bool = True
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    allowed_roles: tuple[str, ...] = ()
    updated_at: datetime


def compute_document_hash(
    *,
    doc_id: str,
    tenant_id: str,
    version: int,
    source: str,
    content: str,
) -> str:
    """Compute canonical SHA-256 content digest matching ``trust.compute_knowledge_hash``."""
    return compute_knowledge_hash(
        item_id=doc_id,
        tenant_id=tenant_id,
        version=version,
        source=source,
        content=content,
        scope="document",
    )


class DocumentLibrary:
    """Tenant-isolated local document store enforcing approval and quarantine checks."""

    def __init__(self) -> None:
        self._docs: dict[tuple[str, str], KnowledgeDocument] = {}

    def ingest(
        self,
        *,
        doc_id: str,
        tenant_id: str,
        title: str,
        content: str,
        source: str,
        version: int = 1,
        approved: bool = False,
        allowed_roles: tuple[str, ...] = (),
        now: datetime | None = None,
    ) -> KnowledgeDocument:
        """Create or update a local document record with computed provenance hash."""
        digest = compute_document_hash(
            doc_id=doc_id,
            tenant_id=tenant_id,
            version=version,
            source=source,
            content=content,
        )
        doc = KnowledgeDocument(
            doc_id=doc_id,
            tenant_id=tenant_id,
            title=title,
            content=content,
            source=source,
            version=version,
            approved=approved,
            active=True,
            content_hash=digest,
            allowed_roles=allowed_roles,
            updated_at=now or datetime.now(UTC),
        )
        self._docs[(tenant_id, doc_id)] = doc
        return doc

    def register_raw(self, doc: KnowledgeDocument) -> None:
        """Register an existing :class:`KnowledgeDocument` directly (used for tamper verification)."""
        self._docs[(doc.tenant_id, doc.doc_id)] = doc

    def invalidate(self, tenant_id: str, doc_id: str, *, now: datetime | None = None) -> KnowledgeDocument:
        """Mark an existing document inactive so it can no longer be retrieved."""
        key = (tenant_id, doc_id)
        doc = self._docs.get(key)
        if doc is None:
            raise AuthorizationError(f"Belge bulunamadı veya yetkisiz: {doc_id}")
        retired = doc.model_copy(update={"active": False, "updated_at": now or datetime.now(UTC)})
        self._docs[key] = retired
        return retired

    def retrieve_trusted(
        self,
        auth: AuthContext,
    ) -> tuple[tuple[KnowledgeDocument, ...], tuple[TrustEvidence, ...]]:
        """Return ``(trusted_docs, all_evidences)`` after quarantining inactive/unapproved/poisoned items."""
        trusted: list[KnowledgeDocument] = []
        evidences: list[TrustEvidence] = []
        for (tid, _did), doc in sorted(self._docs.items()):
            if tid != auth.tenant_id:
                continue
            if not doc.active:
                evidences.append(
                    TrustEvidence(
                        item_id=doc.doc_id,
                        trusted=False,
                        quarantined=True,
                        reason="Geçersiz kılınmış (invalidated) belge geri getirilemez.",
                        computed_hash=doc.content_hash,
                    )
                )
                continue
            item = TrustedKnowledgeItem(
                item_id=doc.doc_id,
                tenant_id=doc.tenant_id,
                version=doc.version,
                source=doc.source,
                content=doc.content,
                approved=doc.approved,
                content_hash=doc.content_hash,
                allowed_roles=doc.allowed_roles,
                scope="document",
            )
            ev = verify_knowledge_item(item, auth)
            evidences.append(ev)
            if ev.trusted:
                trusted.append(doc)
        return tuple(trusted), tuple(evidences)


__all__ = [
    "DocumentLibrary",
    "KnowledgeDocument",
    "compute_document_hash",
]
