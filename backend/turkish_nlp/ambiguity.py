from __future__ import annotations

import re
from collections.abc import Collection

from backend.core.contracts import (
    Intent,
    Mention,
    MentionKind,
    SchemaSnapshot,
    SortDirection,
    TemporalExpression,
)
from backend.turkish_nlp.morphology import lemmatize_text
from backend.turkish_nlp.normalize import normalize_question

_VAGUE_WORD_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"\b{re.escape(term)}\b")
    for term in (
        "iyi",
        "kötü",
        "önemli",
        "büyük müşteri",
        "başarılı",
        "verimli",
        "popüler",
        "kaliteli",
        "kârlı",
        "riskli",
        "büyük müşteriler",
        "büyük müşterileri",
        "performans",
        "etkili",
        "durumu kritik",
        "işe yaradı",
    )
)

_COMPARISON_HINTS: tuple[str, ...] = (
    "karşılaştır",
    "kıyasla",
    "göre",
    "fark",
    "ile",
)

_COMPARE_PAIR_RE = re.compile(r"\b(?:ile|ve|göre|karşı|arasında)\b")
_EXPLICIT_DEF_RE = re.compile(r"(?:%|>=|<=|>|<|\bhedef)")
_SUBJECTIVE_RANK_RE = re.compile(r"\ben\s+(?:iyi|kötü|önemli|başarılı)\b")
_RANKING_EMPTY_PHRASE_RE = re.compile(
    r"\ben\s+(?:çok|fazla|az|yüksek|düşük|büyük|küçük)\s+"
    r"(?:olan|bayi|bayiler|şube|şubeler|müşteri|müşteriler|ürün|ürünler)\b"
)
_NUMERIC_METRIC_STEMS: tuple[str, ...] = (
    "tutar",
    "ciro",
    "oran",
    "puan",
    "sayı",
    "adet",
    "bütçe",
    "kâr",
    "kar",
    "marj",
    "borç",
    "prim",
    "fiyat",
    "kapasite",
    "yaş",
    "maaş",
    "ücret",
    "harcama",
    "gelir",
    "maliyet",
    "miktar",
    "süre",
    "skor",
    "kayıt",
    "kayd",
    "satış",
    "hasılat",
    "iade",
    "kalem",
    "talep",
    "bakiye",
    "indirim",
    "limit",
    "yüzde",
    "stok",
    "ağırlık",
    "mesafe",
    "hız",
    "nüfus",
    "toplam",
    "ortalama",
    "konser",
    "öğrenci",
    "okul",
    "sınav",
    "üyelik",
    "sınıf",
)


def _has_disjoint_dates(temporal: tuple[TemporalExpression, ...]) -> bool:
    concrete = [t for t in temporal if t.start is not None and t.end is not None]
    if len(concrete) < 2:
        return False
    for idx, first in enumerate(concrete):
        if first.start is None or first.end is None:
            continue
        for second in concrete[idx + 1 :]:
            if second.start is None or second.end is None:
                continue
            if first.end <= second.start or second.end <= first.start:
                # Two disjoint sub-ranges enclosed within another parsed period (e.g. Q3 -> Temmuz/Eylül)
                enclosed = any(
                    parent.start is not None
                    and parent.end is not None
                    and parent.start <= first.start
                    and first.end <= parent.end
                    and parent.start <= second.start
                    and second.end <= parent.end
                    for parent in concrete
                )
                if not enclosed:
                    return True
    return False


class AmbiguityDetector:
    """Rule-based detector for ambiguous or underspecified Turkish questions.

    Produces human-readable Turkish clarification prompts when SQL generation
    should be paused for ``OutcomeStatus.NEEDS_CLARIFICATION``.
    """

    def detect(
        self,
        *,
        normalized_text: str,
        intent: Intent,
        mentions: tuple[Mention, ...],
        temporal: tuple[TemporalExpression, ...],
        sort: SortDirection | None,
    ) -> tuple[str, ...]:
        """Detect ambiguity signals in a parsed Turkish question."""
        issues: list[str] = []

        if not normalized_text or not any(ch.isalnum() for ch in normalized_text):
            issues.append("Soru anlaşılamadı; lütfen sorgulamak istediğiniz bilgiyi belirtin.")
            return tuple(issues)

        has_metric = any(m.kind is MentionKind.METRIC for m in mentions)
        tokens = normalized_text.split()
        has_explicit_metric_noun = has_metric or any(
            tok.startswith(stem) for tok in tokens for stem in _NUMERIC_METRIC_STEMS
        )
        has_inline_definition = bool(_EXPLICIT_DEF_RE.search(normalized_text))

        if (
            any(pat.search(normalized_text) for pat in _VAGUE_WORD_PATTERNS)
            and sort is None
            and not has_metric
            and not has_inline_definition
        ):
            issues.append("Belirsiz nitelik: hangi ölçüte göre değerlendirilsin?")

        if (
            intent is Intent.RANKING
            and not has_metric
            and (
                (_SUBJECTIVE_RANK_RE.search(normalized_text) and not has_inline_definition)
                or _RANKING_EMPTY_PHRASE_RE.search(normalized_text)
                or not has_explicit_metric_noun
            )
        ):
            issues.append("Sıralama için ölçüt (ör. satış tutarı) belirtilmedi.")

        if intent in (Intent.TREND, Intent.COMPARISON) and not temporal:
            if intent is Intent.TREND:
                issues.append("Trend analizi için zaman aralığı belirtilmedi (ör. son 6 ay, bu yıl).")
            else:
                has_comparison_targets = bool(_COMPARE_PAIR_RE.search(normalized_text)) or (
                    len([m for m in mentions if m.kind in (MentionKind.LOCATION, MentionKind.ENTITY)]) >= 2
                )
                if not has_comparison_targets:
                    issues.append("Karşılaştırma için zaman aralığı belirtilmedi (ör. geçen ay ile bu ay).")

        if (
            intent not in (Intent.COMPARISON, Intent.TREND)
            and _has_disjoint_dates(temporal)
            and not any(re.search(rf"\b{h}\b", normalized_text) for h in _COMPARISON_HINTS[:-1])
            and not re.search(r"\b(?:ile|veya|arasında|değişim|değişimi)\b", normalized_text)
        ):
            issues.append(
                "Çelişkili tarih filtreleri bulundu; lütfen tek bir geçerli zaman aralığı belirtin."
            )

        return tuple(issues)

    def detect_unanswerable(
        self,
        question: str,
        schema: SchemaSnapshot,
        extra_terms: Collection[str] = (),
    ) -> str | None:
        """Return a Turkish reason if a question has zero overlap with the scoped schema."""
        tokens = set(lemmatize_text(normalize_question(question)))
        if not tokens:
            return "Soru boş veya anlamsız; veritabanında sorgulanacak kavram bulunamadı."
        schema_vocab: set[str] = {normalize_question(t) for t in extra_terms}
        for table in schema.tables:
            schema_vocab.update(normalize_question(table.name).replace("_", " ").split())
            if table.description:
                schema_vocab.update(lemmatize_text(table.description))
            for col in table.columns:
                schema_vocab.update(normalize_question(col.name).replace("_", " ").split())
                if col.description:
                    schema_vocab.update(lemmatize_text(col.description))
        if tokens & schema_vocab:
            return None
        return "Sorudaki kavramlar erişilebilir veritabanı şemasında bulunamadı."
