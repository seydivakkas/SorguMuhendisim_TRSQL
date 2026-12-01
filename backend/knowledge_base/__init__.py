"""Enterprise knowledge store: business rules, metric definitions, metadata
and few-shot examples, owned and approved by the institution (not by the model).
"""

from __future__ import annotations

from backend.knowledge_base.documents import (
    DocumentLibrary,
    KnowledgeDocument,
    compute_document_hash,
)
from backend.knowledge_base.glossary import (
    BusinessGlossary,
    GlossaryEntry,
    GlossaryLookupResult,
)
from backend.knowledge_base.rules import (
    RuleResolution,
    RuleVersion,
    VersionedRuleStore,
    compute_rule_source_hash,
)
from backend.knowledge_base.store import (
    InMemoryKnowledgeBase,
    MetadataEntry,
    fold_turkish_diacritics,
    load_knowledge_base,
    tr_casefold,
)
from backend.knowledge_base.trust import (
    TrustedKnowledgeItem,
    TrustEvidence,
    compute_knowledge_hash,
    filter_trusted_knowledge,
    verify_knowledge_item,
)

__all__ = [
    "BusinessGlossary",
    "DocumentLibrary",
    "GlossaryEntry",
    "GlossaryLookupResult",
    "InMemoryKnowledgeBase",
    "KnowledgeDocument",
    "MetadataEntry",
    "RuleResolution",
    "RuleVersion",
    "TrustEvidence",
    "TrustedKnowledgeItem",
    "VersionedRuleStore",
    "compute_document_hash",
    "compute_knowledge_hash",
    "compute_rule_source_hash",
    "filter_trusted_knowledge",
    "fold_turkish_diacritics",
    "load_knowledge_base",
    "tr_casefold",
    "verify_knowledge_item",
]
