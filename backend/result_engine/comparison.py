"""Period-over-period Decimal percentage change with explicit zero/negative base policies (V2/F9.06)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

from backend.core import Contract
from backend.result_engine.builder import format_tr_number

ZeroBasePolicy = Literal["undefined", "error"]
NegativeBasePolicy = Literal["abs_denominator", "undefined"]
ComparisonStatus = Literal["computed", "undefined_zero_base", "undefined_negative_base"]


class ComparisonValue(Contract):
    """Exact Decimal period-over-period change and percentage growth."""

    current_value: Decimal
    previous_value: Decimal
    delta_value: Decimal
    pct_change: Decimal | None
    is_defined: bool
    status: ComparisonStatus
    formatted_pct: str


def _to_dec(raw: Any, *, field_name: str) -> Decimal:
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} boolean olamaz.")
    if isinstance(raw, Decimal):
        return raw
    try:
        return Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} Decimal değere dönüştürülemedi: {raw!r}") from exc


def compute_period_comparison(
    *,
    current_value: Decimal | int | float | str,
    previous_value: Decimal | int | float | str,
    zero_base_policy: ZeroBasePolicy = "undefined",
    negative_base_policy: NegativeBasePolicy = "abs_denominator",
) -> ComparisonValue:
    """Compute ``(new - old) / old`` cleanly without inventing division-by-zero percentages."""
    cur = _to_dec(current_value, field_name="current_value")
    prev = _to_dec(previous_value, field_name="previous_value")
    delta = cur - prev

    if prev == Decimal("0"):
        if zero_base_policy == "error":
            raise ZeroDivisionError("Önceki dönem değeri sıfır olduğu için yüzdesel değişim tanımlı değil.")
        return ComparisonValue(
            current_value=cur,
            previous_value=prev,
            delta_value=delta,
            pct_change=None,
            is_defined=False,
            status="undefined_zero_base",
            formatted_pct="Tanımsız",
        )

    if prev < Decimal("0") and negative_base_policy == "undefined":
        return ComparisonValue(
            current_value=cur,
            previous_value=prev,
            delta_value=delta,
            pct_change=None,
            is_defined=False,
            status="undefined_negative_base",
            formatted_pct="Tanımsız",
        )

    denom = abs(prev) if prev < Decimal("0") else prev
    pct = ((delta / denom) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "+" if pct > Decimal("0") else ""
    return ComparisonValue(
        current_value=cur,
        previous_value=prev,
        delta_value=delta,
        pct_change=pct,
        is_defined=True,
        status="computed",
        formatted_pct=f"{sign}%{format_tr_number(pct)}",
    )


__all__ = [
    "ComparisonStatus",
    "ComparisonValue",
    "NegativeBasePolicy",
    "ZeroBasePolicy",
    "compute_period_comparison",
]
