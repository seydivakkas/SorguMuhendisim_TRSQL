"""Cross-lingual Turkish-to-code value mapping grounded in glossary codes without PII sampling (V2/F1.08)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core import Contract, ScopedSchemaRef
from backend.knowledge_base import fold_turkish_diacritics, tr_casefold
from backend.rag.values import DEFAULT_PII_COLUMN_TOKENS, levenshtein_distance


class ApprovedValueCode(Contract):
    """Institution-approved canonical code entry for cross-lingual value normalization."""

    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    canonical_code: str = Field(min_length=1)
    synonyms: tuple[str, ...] = Field(min_length=1)
    is_pii: bool = False


class ValueEvidence(Contract):
    """Cross-lingual value linking decision or explicit ambiguity clarification."""

    mention: str = Field(min_length=1)
    qualified_table: str | None = None
    column_name: str | None = None
    resolved_code: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    ambiguous: bool = False
    clarification_candidates: tuple[str, ...] = ()
    reason: str


def _is_pii_column(column_name: str, entry: ApprovedValueCode) -> bool:
    if entry.is_pii:
        return True
    lowered = tr_casefold(column_name)
    return any(tok in lowered for tok in DEFAULT_PII_COLUMN_TOKENS)


def _norm(text: str) -> str:
    return fold_turkish_diacritics(tr_casefold(text.strip()))


class CrossLingualValueMapper:
    """Resolve Turkish mention literals to approved schema codes without sampling PII columns."""

    def __init__(self, codes: Sequence[ApprovedValueCode], *, ambiguity_margin: float = 0.08) -> None:
        self._codes = tuple(codes)
        self._margin = ambiguity_margin

    def resolve(
        self,
        mention: str,
        scoped: ScopedSchemaRef,
        *,
        target_table: str | None = None,
        target_column: str | None = None,
    ) -> ValueEvidence:
        """Resolve ``mention`` strictly against authorized columns in ``scoped``."""
        norm_mention = _norm(mention)
        if not norm_mention:
            raise ValueError("mention boş olamaz.")

        allowed_pairs: set[tuple[str, str]] = set()
        for tbl in scoped.tables:
            for col in tbl.columns:
                allowed_pairs.add((tbl.qualified_name.lower(), col.name.lower()))
                allowed_pairs.add((tbl.table_name.lower(), col.name.lower()))

        scored: list[tuple[float, ApprovedValueCode]] = []
        for entry in self._codes:
            tkey = entry.qualified_table.lower()
            ckey = entry.column_name.lower()
            if (tkey, ckey) not in allowed_pairs:
                continue
            if target_table and target_table.lower() != tkey:
                continue
            if target_column and target_column.lower() != ckey:
                continue
            if _is_pii_column(entry.column_name, entry):
                continue

            best_sim = 0.0
            for syn in entry.synonyms:
                norm_syn = _norm(syn)
                if norm_syn == norm_mention:
                    best_sim = 1.0
                    break
                dist = levenshtein_distance(norm_mention, norm_syn)
                max_len = max(len(norm_mention), len(norm_syn), 1)
                sim = max(0.0, 1.0 - (dist / max_len))
                if sim >= 0.72:
                    best_sim = max(best_sim, sim)

            if best_sim > 0.0:
                scored.append((best_sim, entry))

        if not scored:
            return ValueEvidence(
                mention=mention,
                qualified_table=target_table,
                column_name=target_column,
                resolved_code=None,
                confidence=0.0,
                ambiguous=False,
                reason="Yetkili sözlükte eşleşen kod bulunamadı.",
            )

        scored.sort(key=lambda pair: (-pair[0], pair[1].canonical_code))
        top_score, top_entry = scored[0]

        competing_codes = [
            entry.canonical_code
            for sc, entry in scored
            if (top_score - sc) <= self._margin and entry.canonical_code != top_entry.canonical_code
        ]
        if competing_codes:
            all_cands = tuple(dict.fromkeys([top_entry.canonical_code, *competing_codes]))
            return ValueEvidence(
                mention=mention,
                qualified_table=top_entry.qualified_table,
                column_name=top_entry.column_name,
                resolved_code=None,
                confidence=round(top_score, 4),
                ambiguous=True,
                clarification_candidates=all_cands,
                reason="Birden fazla kod adayı çakıştığı için netleştirme gerekiyor.",
            )

        return ValueEvidence(
            mention=mention,
            qualified_table=top_entry.qualified_table,
            column_name=top_entry.column_name,
            resolved_code=top_entry.canonical_code,
            confidence=round(top_score, 4),
            ambiguous=False,
            reason="Onaylı değer sözlüğü ile eşleşti.",
        )


__all__ = [
    "ApprovedValueCode",
    "CrossLingualValueMapper",
    "ValueEvidence",
]
