"""Tenant-scoped Turkish Business Glossary (V2/F4.03)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ConfigError
from backend.knowledge_base.store import fold_turkish_diacritics, tr_casefold


class GlossaryEntry(Contract):
    """Approved or draft canonical term mapping within a tenant."""

    tenant_id: str = Field(min_length=1)
    term_id: str = Field(min_length=1)
    canonical_term: str = Field(min_length=1)
    synonyms: tuple[str, ...] = ()
    target_concept: str = Field(min_length=1)
    locale: str = "tr-TR"
    source: str = Field(min_length=1)
    approved: bool = False


class GlossaryLookupResult(Contract):
    """Result of resolving a natural-language phrase against ``BusinessGlossary``."""

    query_term: str
    matches: tuple[GlossaryEntry, ...]
    ambiguous: bool
    clarification_prompt: str | None = None


class BusinessGlossary:
    """Tenant-isolated glossary supporting Turkish casefolding and conflict clarification."""

    def __init__(self, entries: Sequence[GlossaryEntry] = ()) -> None:
        self._entries: dict[tuple[str, str], GlossaryEntry] = {}
        for entry in entries:
            self.register(entry)

    def register(self, entry: GlossaryEntry) -> None:
        key = (entry.tenant_id, entry.term_id)
        if key in self._entries:
            raise ConfigError(f"Sözlük terimi zaten kayıtlı: {entry.tenant_id}/{entry.term_id}")
        self._entries[key] = entry

    def lookup(self, tenant_id: str, term: str) -> GlossaryLookupResult:
        """Resolve ``term`` against approved entries of ``tenant_id``."""
        q_tr = tr_casefold(term.strip())
        q_ascii = fold_turkish_diacritics(q_tr)
        if not q_tr:
            return GlossaryLookupResult(query_term=term, matches=(), ambiguous=False)

        matched: list[GlossaryEntry] = []
        for (tid, _term_id), entry in sorted(self._entries.items()):
            if tid != tenant_id or not entry.approved:
                continue
            candidates = (entry.canonical_term, *entry.synonyms)
            folded = {tr_casefold(c.strip()) for c in candidates if c.strip()}
            ascii_folded = {fold_turkish_diacritics(f) for f in folded}
            if q_tr in folded or q_ascii in ascii_folded:
                matched.append(entry)

        concepts = sorted({m.target_concept for m in matched})
        if len(concepts) > 1:
            labels = ", ".join(f"'{m.canonical_term}' ({m.target_concept})" for m in matched)
            return GlossaryLookupResult(
                query_term=term,
                matches=tuple(matched),
                ambiguous=True,
                clarification_prompt=(
                    f"'{term}' ifadesi birden fazla tanımla eşleşiyor ({labels}); "
                    "hangisini kastettiğinizi netleştirir misiniz?"
                ),
            )
        return GlossaryLookupResult(
            query_term=term,
            matches=tuple(matched),
            ambiguous=False,
        )


__all__ = ["BusinessGlossary", "GlossaryEntry", "GlossaryLookupResult"]
