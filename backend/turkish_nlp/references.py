"""Turkish entity anaphora/reference resolution with ambiguity clarification (V2/F7.04)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from pydantic import Field

from backend.core.contracts import Contract
from backend.turkish_nlp.normalize import normalize_ascii_turkish, strip_suffix, tr_casefold

_DEMO_NOUN_RE = re.compile(r"\b(?:bu|su|o)\s+([a-zçğıöşü]+)\b")


class AntecedentCandidate(Contract):
    """Recent conversational entity candidate with type and recency turn distance."""

    entity_id: str = Field(min_length=1)
    entity_type: str = Field(min_length=1)
    label: str = Field(min_length=1)
    turn_distance: int = Field(ge=0)


class ReferenceResolution(Contract):
    """Entity anaphora binding result or clarification prompt when tied."""

    anaphora: str
    resolved_entity_id: str | None = None
    resolved_label: str | None = None
    ambiguous: bool = False
    candidate_labels: tuple[str, ...] = ()
    reason: str


_GENITIVE_SUFFIXES = ("nin", "nun", "nün", "nın", "sin", "sun", "sün", "sın", "in", "un", "ün", "ın")


def _norm(text: str) -> str:
    stem = strip_suffix(normalize_ascii_turkish(tr_casefold(text.strip())))
    for suf in _GENITIVE_SUFFIXES:
        if len(stem) > len(suf) + 2 and stem.endswith(suf):
            return stem[: -len(suf)]
    return stem


def resolve_entity_reference(
    utterance: str,
    antecedents: Sequence[AntecedentCandidate],
) -> ReferenceResolution:
    """Bind 'bu bayi' etc. to the single top antecedent; ask clarification on competing entities."""
    folded = normalize_ascii_turkish(tr_casefold(utterance.strip()))
    match = _DEMO_NOUN_RE.search(folded)
    if not match:
        return ReferenceResolution(
            anaphora=utterance.strip(),
            ambiguous=False,
            reason="Açık gönderge zamiri bulunamadı.",
        )

    anaphora_text = match.group(0)
    target_type = _norm(match.group(1))
    matching = [
        a
        for a in antecedents
        if _norm(a.entity_type) == target_type or target_type.startswith(_norm(a.entity_type))
    ]
    if not matching:
        return ReferenceResolution(
            anaphora=anaphora_text,
            ambiguous=True,
            reason=f"Önceki turlarda '{match.group(1)}' türünde uygun varlık bulunamadı.",
        )

    min_distance = min(a.turn_distance for a in matching)
    closest = [a for a in matching if a.turn_distance == min_distance]
    if len(closest) > 1:
        labels = tuple(a.label for a in closest)
        return ReferenceResolution(
            anaphora=anaphora_text,
            ambiguous=True,
            candidate_labels=labels,
            reason=(
                f"Son turda birden fazla '{match.group(1)}' adayı var "
                f"({', '.join(labels)}); hangisini kastettiğinizi netleştiriniz."
            ),
        )

    chosen = closest[0]
    return ReferenceResolution(
        anaphora=anaphora_text,
        resolved_entity_id=chosen.entity_id,
        resolved_label=chosen.label,
        ambiguous=False,
        candidate_labels=(chosen.label,),
        reason="En güncel eşleşen varlık bağlandı.",
    )


__all__ = [
    "AntecedentCandidate",
    "ReferenceResolution",
    "resolve_entity_reference",
]
