"""Multi-label column role classification aligned with question intent and type safety (V2/F1.07)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import ColumnInfo, Contract, Intent, ParsedQuestion, ScopedSchemaRef
from backend.schema_linking.type_ranker import SemanticSlotKind, classify_column_type

RoleLabel = Literal["projection", "filter", "group", "order", "measure", "join"]

_TR_UPPER_MAP = str.maketrans({"I": "ı", "İ": "i"})
_TR_TO_ASCII_MAP = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})
_WORD_RE = re.compile(r"[a-z0-9çğıöşü_]+")

_CITY_TOKENS = frozenset({"sehir", "city", "il", "region", "bolge"})
_MEASURE_TOKENS = frozenset(
    {"tutar", "amount", "total", "toplam", "miktar", "qty", "ciro", "revenue", "price", "fiyat"}
)
_FILTER_HINTS = frozenset({"sehir", "city", "il", "durum", "status", "tarih", "date", "yil", "year"})


class RoleAssignment(Contract):
    """Multi-label role assignment for a single authorized column."""

    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    roles: tuple[RoleLabel, ...] = Field(min_length=1)
    primary_role: RoleLabel
    confidence: float = Field(ge=0.0, le=1.0)


class RoleClassificationResult(Contract):
    """Complete column role classification including ambiguity check for uncertain metrics."""

    assignments: tuple[RoleAssignment, ...]
    selected_measure: RoleAssignment | None = None
    ambiguous_measures: tuple[str, ...] = ()
    requires_clarification: bool = False
    clarification_reason: str | None = None


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_TR_UPPER_MAP).casefold().translate(_TR_TO_ASCII_MAP)


def _tokens(text: str) -> set[str]:
    out: set[str] = set()
    for word in _WORD_RE.findall(_fold(text)):
        out.add(word)
        out.update(p for p in word.split("_") if p)
    return out


def _fk_columns(scoped: ScopedSchemaRef) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for tbl in scoped.tables:
        for fk in tbl.grouped_foreign_keys:
            for c in fk.columns:
                pairs.add((tbl.qualified_name.lower(), c.lower()))
            for rc in fk.ref_columns:
                pairs.add((fk.ref_table.lower(), rc.lower()))
    return pairs


def _classify_column(
    *,
    qualified_table: str,
    col: ColumnInfo,
    q_tokens: set[str],
    intent: Intent,
    is_fk: bool,
) -> RoleAssignment:
    kind = classify_column_type(col.data_type)
    ctoks = _tokens(col.name)
    roles: list[RoleLabel] = []
    confidence = 0.6

    if col.is_primary_key or is_fk or col.name.lower().endswith("_id"):
        roles.append("join")
        roles.append("filter")
        confidence = 0.85

    if kind is SemanticSlotKind.NUMERIC and not col.is_primary_key and not is_fk:
        roles.append("measure")
        if intent in {Intent.AGGREGATE, Intent.TREND, Intent.RANKING} or (ctoks & _MEASURE_TOKENS):
            roles.append("projection")
            if intent is Intent.RANKING:
                roles.append("order")
            confidence = 0.92 if (q_tokens & _MEASURE_TOKENS or ctoks & q_tokens) else 0.78

    if kind in {SemanticSlotKind.CATEGORICAL, SemanticSlotKind.BOOLEAN}:
        if ctoks & _CITY_TOKENS or ctoks & _FILTER_HINTS or (q_tokens & ctoks):
            roles.append("filter")
            roles.append("group")
            roles.append("projection")
            confidence = 0.9
        elif "filter" not in roles:
            roles.append("filter")
            roles.append("projection")

    if kind is SemanticSlotKind.TEMPORAL:
        roles.extend(["filter", "group", "order"])
        confidence = max(confidence, 0.85)

    if not roles:
        roles.append("projection")

    dedup = tuple(dict.fromkeys(roles))
    primary = dedup[0]
    if "filter" in dedup and (ctoks & _CITY_TOKENS) and primary != "join":
        primary = "filter"
    elif "measure" in dedup and kind is SemanticSlotKind.NUMERIC and not col.is_primary_key:
        primary = "measure"

    return RoleAssignment(
        qualified_table=qualified_table,
        column_name=col.name,
        data_type=col.data_type,
        roles=dedup,
        primary_role=primary,
        confidence=confidence,
    )


def classify_column_roles(
    question: ParsedQuestion | str,
    scoped: ScopedSchemaRef,
    *,
    intent: Intent | None = None,
    canonical_measures: Sequence[str] = (),
) -> RoleClassificationResult:
    """Assign multi-label SQL roles per column and abstain when measure metrics compete ambiguously."""
    raw_q = question.original_text if isinstance(question, ParsedQuestion) else question
    eff_intent = intent or (question.intent if isinstance(question, ParsedQuestion) else Intent.AGGREGATE)
    q_tokens = _tokens(raw_q)
    fk_pairs = _fk_columns(scoped)

    assignments: list[RoleAssignment] = []
    for tbl in scoped.tables:
        for col in tbl.columns:
            is_fk = (tbl.qualified_name.lower(), col.name.lower()) in fk_pairs or (
                tbl.table_name.lower(),
                col.name.lower(),
            ) in fk_pairs
            assignments.append(
                _classify_column(
                    qualified_table=tbl.qualified_name,
                    col=col,
                    q_tokens=q_tokens,
                    intent=eff_intent,
                    is_fk=is_fk,
                )
            )

    measures = [a for a in assignments if a.primary_role == "measure"]
    canonical_set = {c.strip().lower() for c in canonical_measures}

    selected_measure: RoleAssignment | None = None
    ambiguous_names: tuple[str, ...] = ()
    requires_clarification = False
    reason: str | None = None

    if eff_intent in {Intent.AGGREGATE, Intent.TREND, Intent.RANKING} and measures:
        canonical_hits = [
            m
            for m in measures
            if f"{m.qualified_table.lower()}.{m.column_name.lower()}" in canonical_set
            or m.column_name.lower() in canonical_set
        ]
        if len(canonical_hits) == 1:
            selected_measure = canonical_hits[0]
        else:
            # Score measures by direct question-token overlap with column name
            scored_m: list[tuple[int, RoleAssignment]] = []
            for m in measures:
                overlap = len(_tokens(m.column_name) & q_tokens)
                scored_m.append((overlap, m))
            scored_m.sort(key=lambda pair: (-pair[0], -pair[1].confidence))
            top_overlap = scored_m[0][0]
            tied = [
                f"{m.qualified_table}.{m.column_name}"
                for ov, m in scored_m
                if ov == top_overlap and abs(m.confidence - scored_m[0][1].confidence) <= 0.05
            ]
            if len(tied) > 1:
                ambiguous_names = tuple(tied)
                requires_clarification = True
                reason = f"Birden fazla sayısal ölçü adayı eşit/belirsiz: {', '.join(tied)}"
            else:
                selected_measure = scored_m[0][1]

    return RoleClassificationResult(
        assignments=tuple(assignments),
        selected_measure=selected_measure,
        ambiguous_measures=ambiguous_names,
        requires_clarification=requires_clarification,
        clarification_reason=reason,
    )


__all__ = [
    "RoleAssignment",
    "RoleClassificationResult",
    "RoleLabel",
    "classify_column_roles",
]
