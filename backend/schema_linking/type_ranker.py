"""Data-type-aware column ranking rejecting meaningless type/operation pairs (V2/F1.03)."""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum
from typing import Literal

from pydantic import Field

from backend.core import ColumnInfo, Contract, ScopedSchemaRef

_TR_UPPER_MAP = str.maketrans({"I": "ı", "İ": "i"})
_TR_TO_ASCII_MAP = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})
_WORD_RE = re.compile(r"[a-z0-9çğıöşü_]+")

AggOperation = Literal["sum", "avg", "count", "min", "max", "filter", "group", "select"]


class SemanticSlotKind(StrEnum):
    """Coarse SQL data type families used for operation compatibility checks."""

    NUMERIC = "numeric"
    TEMPORAL = "temporal"
    BOOLEAN = "boolean"
    CATEGORICAL = "categorical"
    UNKNOWN = "unknown"


class TypeCompatibility(Contract):
    """Compatibility score and admissibility flag for a column under an operation."""

    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    type_kind: SemanticSlotKind
    requested_operation: AggOperation
    compatibility: float = Field(ge=0.0, le=1.0)
    permitted: bool
    reason: str


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_TR_UPPER_MAP).casefold().translate(_TR_TO_ASCII_MAP)


def classify_column_type(data_type: str) -> SemanticSlotKind:
    """Map raw SQL column type string into a normalized semantic slot kind."""
    dt = data_type.strip().lower()
    if any(tok in dt for tok in ("int", "dec", "num", "float", "double", "real", "money", "bigint")):
        return SemanticSlotKind.NUMERIC
    if any(tok in dt for tok in ("date", "time", "stamp", "year")):
        return SemanticSlotKind.TEMPORAL
    if "bool" in dt or dt == "bit":
        return SemanticSlotKind.BOOLEAN
    if any(tok in dt for tok in ("char", "text", "str", "clob", "uuid", "enum", "json")):
        return SemanticSlotKind.CATEGORICAL
    return SemanticSlotKind.UNKNOWN


def infer_operation_from_question(question: str) -> AggOperation:
    """Infer primary SQL operation from Turkish/English keywords."""
    tokens = set(_WORD_RE.findall(_fold(question)))
    if tokens & {"ortalama", "ortalamasi", "avg", "average", "mean"}:
        return "avg"
    if tokens & {"toplam", "toplami", "sum", "ciro", "tutar", "tutari", "total"}:
        return "sum"
    if tokens & {"en_buyuk", "maksimum", "max", "yuksek"}:
        return "max"
    if tokens & {"en_kucuk", "minimum", "min", "dusuk"}:
        return "min"
    if tokens & {"sayisi", "kac", "adet", "count"}:
        return "count"
    if tokens & {"gore", "bazinda", "group"}:
        return "group"
    return "select"


_COMPAT_MATRIX: dict[tuple[AggOperation, SemanticSlotKind], tuple[float, bool, str]] = {
    ("sum", SemanticSlotKind.NUMERIC): (1.0, True, "Sayısal alan SUM için uygundur."),
    ("sum", SemanticSlotKind.TEMPORAL): (0.0, False, "Tarih/zaman alanı üzerinde SUM anlamsızdır."),
    ("sum", SemanticSlotKind.BOOLEAN): (0.0, False, "Mantıksal alan üzerinde doğrudan SUM yasaktır."),
    ("sum", SemanticSlotKind.CATEGORICAL): (0.0, False, "Metin alanı üzerinde SUM yasaktır."),
    ("sum", SemanticSlotKind.UNKNOWN): (0.0, False, "Bilinmeyen tip üzerinde SUM cezalandırılır."),
    ("avg", SemanticSlotKind.NUMERIC): (1.0, True, "Sayısal alan AVG/ortalama için uygundur."),
    ("avg", SemanticSlotKind.TEMPORAL): (0.0, False, "Tarih/zaman alanı üzerinde AVG anlamsızdır."),
    ("avg", SemanticSlotKind.BOOLEAN): (0.0, False, "Mantıksal alan üzerinde AVG yasaktır."),
    ("avg", SemanticSlotKind.CATEGORICAL): (0.0, False, "Metin alanı üzerinde AVG yasaktır."),
    ("avg", SemanticSlotKind.UNKNOWN): (0.0, False, "Bilinmeyen tip üzerinde AVG cezalandırılır."),
    ("min", SemanticSlotKind.NUMERIC): (1.0, True, "Sayısal alan MIN için uygundur."),
    ("min", SemanticSlotKind.TEMPORAL): (1.0, True, "Tarih/zaman alanı MIN için uygundur."),
    ("min", SemanticSlotKind.CATEGORICAL): (0.5, True, "Metin alanı sıralanabilir."),
    ("min", SemanticSlotKind.BOOLEAN): (0.2, True, "Mantıksal alan sınırlı sıralanabilir."),
    ("min", SemanticSlotKind.UNKNOWN): (0.1, False, "Bilinmeyen tip cezalıdır."),
    ("max", SemanticSlotKind.NUMERIC): (1.0, True, "Sayısal alan MAX için uygundur."),
    ("max", SemanticSlotKind.TEMPORAL): (1.0, True, "Tarih/zaman alanı MAX için uygundur."),
    ("max", SemanticSlotKind.CATEGORICAL): (0.5, True, "Metin alanı sıralanabilir."),
    ("max", SemanticSlotKind.BOOLEAN): (0.2, True, "Mantıksal alan sınırlı sıralanabilir."),
    ("max", SemanticSlotKind.UNKNOWN): (0.1, False, "Bilinmeyen tip cezalıdır."),
}


def evaluate_type_compatibility(
    qualified_table: str,
    col: ColumnInfo,
    *,
    operation: AggOperation,
) -> TypeCompatibility:
    """Evaluate compatibility of ``col`` with ``operation`` using an explicit matrix."""
    kind = classify_column_type(col.data_type)
    if (operation, kind) in _COMPAT_MATRIX:
        score, ok, reason = _COMPAT_MATRIX[(operation, kind)]
    elif kind is SemanticSlotKind.UNKNOWN:
        score, ok, reason = (0.15, False, "Bilinmeyen sütun tipi cezalandırıldı.")
    elif operation == "count":
        score, ok, reason = (1.0 if col.is_primary_key else 0.85, True, "COUNT tüm tiplerde çalışır.")
    elif operation == "group":
        score, ok, reason = (
            (1.0, True, "Kategorik/tarih alanı GROUP BY için önceliklidir.")
            if kind in {SemanticSlotKind.CATEGORICAL, SemanticSlotKind.TEMPORAL, SemanticSlotKind.BOOLEAN}
            else (0.4, True, "Sayısal alan ikincil gruplama adayıdır.")
        )
    else:
        score, ok, reason = (0.9, True, "Seçim/filtreleme için uyumludur.")

    return TypeCompatibility(
        qualified_table=qualified_table,
        column_name=col.name,
        data_type=col.data_type,
        type_kind=kind,
        requested_operation=operation,
        compatibility=score,
        permitted=ok,
        reason=reason,
    )


def rank_type_compatible_columns(
    question_or_op: str,
    scoped: ScopedSchemaRef,
    *,
    operation: AggOperation | None = None,
    include_rejected: bool = False,
) -> tuple[TypeCompatibility, ...]:
    """Rank columns inside ``scoped`` by data-type compatibility for the inferred operation."""
    op = operation or infer_operation_from_question(question_or_op)
    results: list[TypeCompatibility] = []
    for tbl in scoped.tables:
        for col in tbl.columns:
            res = evaluate_type_compatibility(tbl.qualified_name, col, operation=op)
            if include_rejected or res.permitted:
                results.append(res)
    results.sort(
        key=lambda item: (-item.compatibility, item.qualified_table.lower(), item.column_name.lower())
    )
    return tuple(results)


__all__ = [
    "AggOperation",
    "SemanticSlotKind",
    "TypeCompatibility",
    "classify_column_type",
    "evaluate_type_compatibility",
    "infer_operation_from_question",
    "rank_type_compatible_columns",
]
