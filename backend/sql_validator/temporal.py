"""Temporal half-open bound, month-end, and timezone/fiscal clarity validation (V2/F3.08)."""

from __future__ import annotations

from datetime import date, timedelta

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core import Contract, Dialect


class TemporalEvidence(Contract):
    """Audit result verifying SQL temporal bounds cover full inclusive/half-open periods."""

    passed: bool
    requires_clarification: bool = False
    detected_bounds: tuple[str, ...] = ()
    reason: str


def _parse_date_literal(raw: str) -> date | None:
    cleaned = raw.strip().strip("'\"")
    try:
        if len(cleaned) >= 10:
            return date.fromisoformat(cleaned[:10])
    except ValueError:
        return None
    return None


def validate_temporal_boundaries(
    sql: str,
    *,
    expected_start: date,
    expected_end_inclusive: date,
    fiscal_calendar_ambiguous: bool = False,
    dst_transition_ambiguous: bool = False,
    dialect: Dialect = Dialect.POSTGRES,
) -> TemporalEvidence:
    """Validate SQL date predicates include full period (e.g. month-end) and flag DST/fiscal ambiguity."""
    if fiscal_calendar_ambiguous or dst_transition_ambiguous:
        return TemporalEvidence(
            passed=False,
            requires_clarification=True,
            reason=(
                "Mali takvim veya yaz/kış saati (DST) geçiş sınırı belirsiz; "
                "sessiz tarih kaydırması yapılmaz, netleştirme gerekiyor."
            ),
        )

    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except (ParseError, TokenError):
        return TemporalEvidence(
            passed=False,
            reason="Tarih sınırı doğrulaması için SQL ayrıştırılamadı.",
        )

    half_open_end = expected_end_inclusive + timedelta(days=1)
    bounds: list[str] = []
    start_ok = False
    end_ok = False

    for btw in tree.find_all(exp.Between):
        low = _parse_date_literal(btw.args["low"].sql(dialect=dialect.value))
        high = _parse_date_literal(btw.args["high"].sql(dialect=dialect.value))
        if low is not None and high is not None:
            bounds.append(f"BETWEEN {low.isoformat()} AND {high.isoformat()}")
            if low == expected_start:
                start_ok = True
            if high == expected_end_inclusive:
                end_ok = True

    for gte_node in tree.find_all(exp.GTE):
        if isinstance(gte_node.left, exp.Column):
            d = _parse_date_literal(gte_node.right.sql(dialect=dialect.value))
            if d is not None:
                bounds.append(f">= {d.isoformat()}")
                if d == expected_start:
                    start_ok = True

    for lt_node in tree.find_all(exp.LT):
        if isinstance(lt_node.left, exp.Column):
            d = _parse_date_literal(lt_node.right.sql(dialect=dialect.value))
            if d is not None:
                bounds.append(f"< {d.isoformat()}")
                if d == half_open_end:
                    end_ok = True

    for lte_node in tree.find_all(exp.LTE):
        if isinstance(lte_node.left, exp.Column):
            d = _parse_date_literal(lte_node.right.sql(dialect=dialect.value))
            if d is not None:
                bounds.append(f"<= {d.isoformat()}")
                if d == expected_end_inclusive:
                    end_ok = True

    passed = start_ok and end_ok
    return TemporalEvidence(
        passed=passed,
        requires_clarification=False,
        detected_bounds=tuple(bounds),
        reason=(
            "Ay sonu / dönem sınırları tam olarak kapsanıyor."
            if passed
            else f"Tarih sınırı eksik veya dönem sonunu ({expected_end_inclusive.isoformat()}) kesiyor."
        ),
    )


__all__ = [
    "TemporalEvidence",
    "validate_temporal_boundaries",
]
