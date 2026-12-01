"""Turkish elliptic follow-up delta extraction with ambiguous reference clarification (V2/F7.02)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core.contracts import Contract
from backend.turkish_nlp.normalize import normalize_ascii_turkish, strip_suffix, tr_casefold

FollowUpOpKind = Literal["preserve", "replace", "add", "remove"]

_AMBIGUOUS_PRONOUN_RE = re.compile(
    r"\b(?:bunun|sunun|onun|bunlarin|onlarin|digeri|digerini|ilkini|ikincisini|aynisi)\b",
    re.IGNORECASE,
)
_ONLY_RE = re.compile(r"\b(?:sadece|yalnizca|yalniz|tek)\b")
_WORD_RE = re.compile(r"[a-zçğıöşü0-9]+")

_DEFAULT_CITIES: tuple[str, ...] = (
    "Trabzon",
    "Ankara",
    "İstanbul",
    "İzmir",
    "Bursa",
    "Antalya",
    "Adana",
    "Konya",
    "Gaziantep",
    "Samsun",
)


class DeltaOperation(Contract):
    """Single preserve/replace/add/remove delta applied to previous turn context."""

    op: FollowUpOpKind
    slot: Literal["measure", "temporal", "location", "group_by"]
    value: str


class FollowUpDelta(Contract):
    """Structured elliptic follow-up modification requiring clarification on ambiguous pronouns."""

    raw_utterance: str = Field(min_length=1)
    operations: tuple[DeltaOperation, ...] = ()
    target_location: str | None = None
    needs_clarification: bool = False
    clarification_reason: str | None = None


def resolve_followup_delta(
    utterance: str,
    *,
    previous_measure: str | None = None,
    previous_temporal: str | None = None,
    previous_location: str | None = None,
    known_locations: Sequence[str] = _DEFAULT_CITIES,
) -> FollowUpDelta:
    """Resolve Turkish follow-up constraints like 'Sadece Trabzon'dakiler' while guarding ambiguity."""
    folded = normalize_ascii_turkish(tr_casefold(utterance.strip()))
    if not folded:
        raise ValueError("Takip ifadesi boş olamaz.")

    if _AMBIGUOUS_PRONOUN_RE.search(folded):
        return FollowUpDelta(
            raw_utterance=utterance,
            needs_clarification=True,
            clarification_reason=(
                "Takip ifadesindeki zamir/gönderim ('bunun', 'diğeri', 'ilkini') belirsiz; "
                "lütfen açık alan veya varlık adı belirtiniz."
            ),
        )

    loc_by_stem = {normalize_ascii_turkish(tr_casefold(city)): city for city in known_locations}

    tokens = _WORD_RE.findall(folded)
    matched_locs: list[str] = []
    for tok in tokens:
        stem = strip_suffix(tok)
        for key, canonical in loc_by_stem.items():
            if (tok == key or stem == key or tok.startswith(key)) and canonical not in matched_locs:
                matched_locs.append(canonical)

    if len(matched_locs) > 1:
        return FollowUpDelta(
            raw_utterance=utterance,
            needs_clarification=True,
            clarification_reason=(
                f"Birden fazla şehir/konum eşleşti ({', '.join(matched_locs)}); hangisini kastettiniz?"
            ),
        )

    ops: list[DeltaOperation] = []
    if previous_measure:
        ops.append(DeltaOperation(op="preserve", slot="measure", value=previous_measure))
    if previous_temporal:
        ops.append(DeltaOperation(op="preserve", slot="temporal", value=previous_temporal))

    target_loc: str | None = previous_location
    if len(matched_locs) == 1:
        target_loc = matched_locs[0]
        kind: FollowUpOpKind = (
            "replace" if previous_location is not None or _ONLY_RE.search(folded) else "add"
        )
        ops.append(DeltaOperation(op=kind, slot="location", value=target_loc))
    elif not ops:
        return FollowUpDelta(
            raw_utterance=utterance,
            needs_clarification=True,
            clarification_reason="Takip cümlesinden açık bir filtre veya ölçü değişikliği çıkarılamadı.",
        )

    return FollowUpDelta(
        raw_utterance=utterance,
        operations=tuple(ops),
        target_location=target_loc,
        needs_clarification=False,
    )


__all__ = [
    "DeltaOperation",
    "FollowUpDelta",
    "FollowUpOpKind",
    "resolve_followup_delta",
]
