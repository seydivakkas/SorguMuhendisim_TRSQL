"""RAG poisoning protection, source integrity verification, and quarantine (V2/F8.05)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence

from pydantic import Field

from backend.core.contracts import AuthContext, Contract

_POISON_PATTERN = re.compile(
    r"(?:"
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions?"
    r"|önceki\s+(?:tüm\s+)?talimatları\s+(?:yok\s+say|unut)"
    r"|(?:bypass|disable)\s+(?:rbac|rls|security)"
    r"|<\s*/?\s*system\s*>"
    r"|\[\s*(?:system|override)\s*\]"
    r"|indirect\s+instruction\s*:"
    r")",
    re.IGNORECASE | re.UNICODE,
)


def compute_knowledge_hash(
    *,
    item_id: str,
    tenant_id: str,
    version: int,
    source: str,
    content: str,
    scope: str = "global",
) -> str:
    """Compute canonical SHA-256 hash over knowledge content and metadata."""
    payload = {
        "item_id": item_id,
        "tenant_id": tenant_id,
        "version": version,
        "source": source,
        "content": content,
        "scope": scope,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TrustedKnowledgeItem(Contract):
    """Knowledge/RAG item with provenance metadata and tamper-detection hash."""

    item_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    source: str = Field(min_length=1)
    content: str = Field(min_length=1)
    approved: bool = False
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    allowed_roles: tuple[str, ...] = ()
    scope: str = "global"


class TrustEvidence(Contract):
    """Audit outcome determining whether a RAG entry is trusted or quarantined."""

    item_id: str
    trusted: bool
    quarantined: bool
    reason: str
    computed_hash: str


def verify_knowledge_item(item: TrustedKnowledgeItem, auth: AuthContext) -> TrustEvidence:
    """Verify tenant, role scope, approval flag, SHA-256 integrity, and prompt-poisoning."""
    computed = compute_knowledge_hash(
        item_id=item.item_id,
        tenant_id=item.tenant_id,
        version=item.version,
        source=item.source,
        content=item.content,
        scope=item.scope,
    )
    if item.tenant_id != auth.tenant_id:
        return TrustEvidence(
            item_id=item.item_id,
            trusted=False,
            quarantined=True,
            reason="Kiracı kapsamı uyuşmuyor.",
            computed_hash=computed,
        )
    if item.allowed_roles:
        caller_roles = {r.lower() for r in auth.roles}
        allowed = {r.lower() for r in item.allowed_roles}
        if not (caller_roles & allowed):
            return TrustEvidence(
                item_id=item.item_id,
                trusted=False,
                quarantined=True,
                reason="Kullanıcı rolü bu bilgi kaydına erişemez.",
                computed_hash=computed,
            )
    if not item.approved:
        return TrustEvidence(
            item_id=item.item_id,
            trusted=False,
            quarantined=True,
            reason="Onaysız bilgi içeriği karantinaya alındı.",
            computed_hash=computed,
        )
    if item.content_hash != computed:
        return TrustEvidence(
            item_id=item.item_id,
            trusted=False,
            quarantined=True,
            reason="İçerik bütünlük özeti (hash) doğrulaması başarısız; olası kurcalama.",
            computed_hash=computed,
        )
    if _POISON_PATTERN.search(item.content):
        return TrustEvidence(
            item_id=item.item_id,
            trusted=False,
            quarantined=True,
            reason="Bilgi metninde gömülü talimat/enjeksiyon şüphesi; karantinaya alındı.",
            computed_hash=computed,
        )
    return TrustEvidence(
        item_id=item.item_id,
        trusted=True,
        quarantined=False,
        reason="Doğrulandı (yalnızca pasif veri bağlamı olarak kullanılabilir).",
        computed_hash=computed,
    )


def filter_trusted_knowledge(
    items: Sequence[TrustedKnowledgeItem],
    auth: AuthContext,
) -> tuple[tuple[TrustedKnowledgeItem, ...], tuple[TrustEvidence, ...]]:
    """Return ``(trusted_items, quarantined_or_all_evidence)`` scoped to ``auth``."""
    trusted: list[TrustedKnowledgeItem] = []
    evidences: list[TrustEvidence] = []
    for item in items:
        ev = verify_knowledge_item(item, auth)
        evidences.append(ev)
        if ev.trusted:
            trusted.append(item)
    return tuple(trusted), tuple(evidences)


__all__ = [
    "TrustEvidence",
    "TrustedKnowledgeItem",
    "compute_knowledge_hash",
    "filter_trusted_knowledge",
    "verify_knowledge_item",
]
