"""Column-level Turkish semantic linking over ScopedSchemaRef (V2/F1.01)."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Sequence
from typing import Literal

from pydantic import Field, model_validator

from backend.core import (
    ApprovedTermNote,
    ColumnInfo,
    Contract,
    QualifiedTable,
    ScopedSchemaRef,
)
from backend.schema_linking.hybrid import EmbeddingPort

_TR_UPPER_MAP = str.maketrans({"I": "ı", "İ": "i"})
_TR_TO_ASCII_MAP = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})
_TOKEN_RE = re.compile(r"[a-z0-9çğıöşü]+")
_SUFFIXES = (
    "larimiz",
    "lerimiz",
    "larindan",
    "lerinden",
    "lari",
    "leri",
    "lar",
    "ler",
    "si",
    "sı",
    "su",
    "sü",
    "ni",
    "nı",
    "nu",
    "nü",
    "da",
    "de",
    "ta",
    "te",
    "ya",
    "ye",
    "yi",
    "yı",
    "i",
    "ı",
    "u",
    "ü",
    "e",
    "a",
)

_BUILTIN_DOMAIN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "satis": ("sales", "orders", "order", "revenue"),
    "tutar": ("amount", "total", "price", "value", "revenue"),
    "miktar": ("quantity", "qty", "count", "amount"),
    "musteri": ("customer", "customers", "client"),
    "tarih": ("date", "created_at", "order_date", "timestamp"),
    "bolum": ("department", "dept", "unit"),
    "gider": ("expense", "expenses", "cost"),
    "fatura": ("invoice", "invoices", "bill"),
    "odeme": ("payment", "payments", "paid"),
    "maas": ("salary", "wage", "payroll"),
}

_NUMERIC_HINTS = frozenset(
    {"tutar", "miktar", "toplam", "ortalama", "ciro", "ucret", "maas", "adet", "amount", "total"}
)
_TEMPORAL_HINTS = frozenset({"tarih", "yil", "ay", "gun", "donem", "date", "year", "month"})
_NUMERIC_TYPES = ("int", "dec", "num", "float", "double", "real", "money")
_TEMPORAL_TYPES = ("date", "time", "stamp")

ColumnRole = Literal["select_measure", "filter", "group_by", "join_key", "order_by"]


def _fold(text: str) -> str:
    lowered = unicodedata.normalize("NFC", text).translate(_TR_UPPER_MAP).casefold()
    return lowered.translate(_TR_TO_ASCII_MAP)


def _stem_token(token: str) -> str:
    folded = _fold(token)
    for suffix in _SUFFIXES:
        if len(folded) > len(suffix) + 2 and folded.endswith(suffix):
            return folded[: -len(suffix)]
    return folded


def _tokenize(text: str) -> tuple[str, ...]:
    raw = _TOKEN_RE.findall(_fold(text))
    tokens: list[str] = []
    for tok in raw:
        for part in tok.split("_"):
            if part:
                stemmed = _stem_token(part)
                tokens.append(stemmed)
                for syn in _BUILTIN_DOMAIN_SYNONYMS.get(stemmed, ()):
                    tokens.append(_fold(syn))
    return tuple(dict.fromkeys(tokens))


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, (dot / (na * nb) + 1.0) / 2.0))


class ColumnRankerWeights(Contract):
    """Non-negative convex weights summing to 1.0 for column scoring."""

    w_lexical: float = Field(default=0.35, ge=0.0, le=1.0)
    w_dense: float = Field(default=0.25, ge=0.0, le=1.0)
    w_type: float = Field(default=0.15, ge=0.0, le=1.0)
    w_glossary: float = Field(default=0.15, ge=0.0, le=1.0)
    w_role: float = Field(default=0.10, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _check_sum(self) -> ColumnRankerWeights:
        total = self.w_lexical + self.w_dense + self.w_type + self.w_glossary + self.w_role
        if not math.isclose(total, 1.0, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError("Ağırlıkların toplamı 1.0 olmalıdır.")
        return self


class ColumnLinkEvidence(Contract):
    """Ranked column link evidence grounded strictly in ``ScopedSchemaRef``."""

    qualified_table: str = Field(min_length=1)
    table_name: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    role: ColumnRole
    score: float = Field(ge=0.0, le=1.0)
    lexical_score: float = Field(ge=0.0, le=1.0)
    dense_score: float = Field(ge=0.0, le=1.0)
    type_score: float = Field(ge=0.0, le=1.0)
    glossary_score: float = Field(ge=0.0, le=1.0)
    role_score: float = Field(ge=0.0, le=1.0)
    matched_terms: tuple[str, ...] = ()


def _type_compatibility(col: ColumnInfo, q_tokens: frozenset[str], role: ColumnRole) -> float:
    dtype = col.data_type.lower()
    wants_num = role == "select_measure" or bool(q_tokens & _NUMERIC_HINTS)
    wants_temp = bool(q_tokens & _TEMPORAL_HINTS)
    is_num = any(t in dtype for t in _NUMERIC_TYPES)
    is_temp = any(t in dtype for t in _TEMPORAL_TYPES)

    if wants_num:
        return 1.0 if is_num else 0.0
    if wants_temp:
        return 1.0 if is_temp else 0.2
    return 0.8


def _role_prior(col: ColumnInfo, role: ColumnRole) -> float:
    dtype = col.data_type.lower()
    is_num = any(t in dtype for t in _NUMERIC_TYPES)
    if role == "select_measure":
        return 1.0 if is_num and not col.is_primary_key else 0.2
    if role == "join_key":
        return 1.0 if col.is_primary_key or col.name.lower().endswith("_id") else 0.3
    if role == "group_by":
        return 1.0 if not is_num and not col.is_primary_key else 0.4
    return 0.7


def _glossary_overlap(
    tbl: QualifiedTable,
    col: ColumnInfo,
    q_tokens: frozenset[str],
    notes_by_target: dict[str, tuple[ApprovedTermNote, ...]],
) -> float:
    qkey = f"{tbl.qualified_name.lower()}.{col.name.lower()}"
    bkey = f"{tbl.table_name.lower()}.{col.name.lower()}"
    matched_notes = (*notes_by_target.get(qkey, ()), *notes_by_target.get(bkey, ()))
    if not matched_notes:
        return 0.0
    best = 0.0
    for note in matched_notes:
        nterms = frozenset(_tokenize(" ".join((note.canonical_term, *note.synonyms))))
        if nterms:
            best = max(best, len(q_tokens & nterms) / max(1, len(nterms)))
    return min(1.0, best)


class ColumnRanker:
    """Rank columns strictly inside a ``ScopedSchemaRef`` with Turkish normalization."""

    def __init__(
        self,
        *,
        weights: ColumnRankerWeights | None = None,
        embedder: EmbeddingPort | None = None,
    ) -> None:
        self._weights = weights or ColumnRankerWeights()
        self._embedder = embedder

    def rank(
        self,
        question: str,
        scoped: ScopedSchemaRef,
        *,
        role: ColumnRole = "select_measure",
        glossary_notes: Sequence[ApprovedTermNote] = (),
        top_k: int = 5,
        require_type_match: bool = True,
    ) -> tuple[ColumnLinkEvidence, ...]:
        """Return top-k ``ColumnLinkEvidence`` candidates from ``scoped`` only."""
        if top_k <= 0:
            raise ValueError("top_k pozitif olmalıdır.")
        q_tokens = frozenset(_tokenize(question))

        notes_map: dict[str, list[ApprovedTermNote]] = {}
        for note in glossary_notes:
            notes_map.setdefault(note.target_concept.strip().lower(), []).append(note)
        notes_by_target = {k: tuple(v) for k, v in notes_map.items()}

        candidates: list[tuple[QualifiedTable, ColumnInfo, str]] = []
        for tbl in scoped.tables:
            for col in tbl.columns:
                descriptor = f"{tbl.qualified_name} {tbl.table_name} {col.name} {col.data_type}"
                candidates.append((tbl, col, descriptor))

        dense_scores: list[float] = [0.0] * len(candidates)
        if self._embedder is not None and candidates:
            vectors = self._embedder.embed([question, *(desc for _, _, desc in candidates)])
            q_vec = vectors[0]
            dense_scores = [_cosine(q_vec, vec) for vec in vectors[1:]]

        scored: list[ColumnLinkEvidence] = []
        w = self._weights
        for idx, (tbl, col, _) in enumerate(candidates):
            t_score = _type_compatibility(col, q_tokens, role)
            if require_type_match and t_score == 0.0:
                continue

            schema_toks = _tokenize(tbl.schema_name or "")
            tbl_toks = _tokenize(tbl.table_name)
            col_toks = _tokenize(col.name)
            all_col_toks = frozenset((*schema_toks, *tbl_toks, *col_toks))

            col_hits = q_tokens & frozenset(col_toks)
            ctx_hits = q_tokens & frozenset((*schema_toks, *tbl_toks))
            if col_toks:
                lex_raw = (0.75 * (len(col_hits) / len(set(col_toks)))) + (
                    0.25 * (len(ctx_hits) / max(1, len(set(tbl_toks) | set(schema_toks))))
                )
            else:
                lex_raw = 0.0
            l_score = min(1.0, lex_raw)
            d_score = dense_scores[idx]
            g_score = _glossary_overlap(tbl, col, q_tokens, notes_by_target)
            r_score = _role_prior(col, role)

            total = (
                w.w_lexical * l_score
                + w.w_dense * d_score
                + w.w_type * t_score
                + w.w_glossary * g_score
                + w.w_role * r_score
            )
            matched = tuple(sorted(q_tokens & all_col_toks))
            scored.append(
                ColumnLinkEvidence(
                    qualified_table=tbl.qualified_name,
                    table_name=tbl.table_name,
                    column_name=col.name,
                    data_type=col.data_type,
                    role=role,
                    score=round(min(1.0, max(0.0, total)), 6),
                    lexical_score=round(l_score, 6),
                    dense_score=round(d_score, 6),
                    type_score=round(t_score, 6),
                    glossary_score=round(g_score, 6),
                    role_score=round(r_score, 6),
                    matched_terms=matched,
                )
            )

        scored.sort(key=lambda item: (-item.score, item.qualified_table.lower(), item.column_name.lower()))
        return tuple(scored[:top_k])


__all__ = [
    "ColumnLinkEvidence",
    "ColumnRanker",
    "ColumnRankerWeights",
    "ColumnRole",
]
