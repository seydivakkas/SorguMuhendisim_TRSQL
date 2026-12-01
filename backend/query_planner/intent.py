"""Typed query intent representation extracted from ParsedQuestion with clarification flags (V2/F2.01)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from pydantic import Field

from backend.core.contracts import Contract, Intent, MentionKind, ParsedQuestion, SortDirection

_TR_UPPER_MAP = str.maketrans({"I": "ı", "İ": "i"})
_TR_TO_ASCII_MAP = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})

_NUMBER_WORDS: dict[str, int] = {
    "bir": 1,
    "iki": 2,
    "uc": 3,
    "dort": 4,
    "bes": 5,
    "alti": 6,
    "yedi": 7,
    "sekiz": 8,
    "dokuz": 9,
    "on": 10,
}
_RANK_LIMIT_RE = re.compile(
    r"\b(?:ilk|en\s+(?:yuksek|cok|fazla|dusuk|az|buyuk|kucuk|iyi|kotu)|top)\s+"
    r"(\d+|bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz|on)\b"
)
_RANK_MARKER_RE = re.compile(r"\b(?:ilk\s+\d+|en\s+(?:yuksek|cok|fazla|dusuk|az|buyuk|kucuk)|top\s+\d+)\b")
_DESC_MARKER_RE = re.compile(r"\b(?:en\s+(?:yuksek|cok|fazla|buyuk|iyi)|ilk)\b")
_ASC_MARKER_RE = re.compile(r"\b(?:en\s+(?:dusuk|az|kucuk|kotu))\b")


class IntentSpec(Contract):
    """Structured query intent specifying target grain, measures, filters, sort, limit, and clarity."""

    intent: Intent
    target_grain: str | None = None
    measures: tuple[str, ...] = ()
    filters: tuple[str, ...] = ()
    group_by: tuple[str, ...] = ()
    sort_direction: SortDirection | None = None
    sort_criterion: str | None = None
    limit: int | None = Field(default=None, gt=0)
    needs_clarification: bool = False
    clarification_reasons: tuple[str, ...] = ()


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_TR_UPPER_MAP).casefold().translate(_TR_TO_ASCII_MAP)


def _infer_rank_limit(folded: str, existing_limit: int | None) -> int | None:
    if existing_limit is not None:
        return existing_limit
    match = _RANK_LIMIT_RE.search(folded)
    if not match:
        return None
    raw = match.group(1)
    if raw.isdigit():
        val = int(raw)
        return val if val > 0 else None
    return _NUMBER_WORDS.get(raw)


def extract_intent_spec(
    question: ParsedQuestion,
    *,
    measure_hints: Sequence[str] = (),
    dimension_hints: Sequence[str] = (),
    filter_hints: Sequence[str] = (),
    target_grain: str | None = None,
) -> IntentSpec:
    """Build :class:`IntentSpec` from ``question`` and linked metric/dimension hints."""
    folded = _fold(question.original_text)
    limit = _infer_rank_limit(folded, question.limit)

    intent = question.intent
    if intent is Intent.UNKNOWN and (limit is not None or _RANK_MARKER_RE.search(folded)):
        intent = Intent.RANKING

    sort_dir = question.sort
    if sort_dir is None:
        if _ASC_MARKER_RE.search(folded):
            sort_dir = SortDirection.ASC
        elif intent is Intent.RANKING or _DESC_MARKER_RE.search(folded):
            sort_dir = SortDirection.DESC

    measures = tuple(
        dict.fromkeys(
            [
                *(m.lemma or m.text for m in question.mentions if m.kind is MentionKind.METRIC),
                *measure_hints,
            ]
        )
    )
    dims = tuple(
        dict.fromkeys(
            [
                *(
                    m.lemma or m.text
                    for m in question.mentions
                    if m.kind in {MentionKind.ENTITY, MentionKind.LOCATION}
                ),
                *dimension_hints,
            ]
        )
    )
    filters = tuple(
        dict.fromkeys(
            [
                *(t.text for t in question.temporal),
                *filter_hints,
            ]
        )
    )

    grain = target_grain or (dims[0] if dims else None)
    sort_criterion = measures[0] if measures else None

    reasons: list[str] = list(question.ambiguities)
    if intent in {Intent.RANKING, Intent.AGGREGATE, Intent.TREND} and not measures:
        reasons.append("Sıralama veya toplulaştırma için ölçü/metrik ölçütü belirtilmemiş.")
    if intent is Intent.RANKING and sort_criterion is None:
        reasons.append("Sıralama yönü veya sıralama ölçütü eksik.")

    dedup_reasons = tuple(dict.fromkeys(reasons))
    return IntentSpec(
        intent=intent,
        target_grain=grain,
        measures=measures,
        filters=filters,
        group_by=dims,
        sort_direction=sort_dir,
        sort_criterion=sort_criterion,
        limit=limit,
        needs_clarification=bool(dedup_reasons),
        clarification_reasons=dedup_reasons,
    )


__all__ = [
    "IntentSpec",
    "extract_intent_spec",
]
