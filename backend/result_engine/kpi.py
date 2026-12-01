"""Deterministic KPI card builder with exact Decimal values and explicit target provenance (V2/F9.04)."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from pydantic import Field

from backend.core import Contract, ExecutionResult, MetricDefinition
from backend.result_engine.builder import format_tr_number
from backend.result_engine.plausibility import ColumnDomainRule, check_result_plausibility


class KPICard(Contract):
    """Single deterministic KPI summary card built strictly from verified rows & metadata."""

    metric_id: str = Field(min_length=1)
    metric_name: str = Field(min_length=1)
    metric_version: int = Field(ge=1)
    actual_value: Decimal
    formatted_value: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    has_target: bool
    target_value: Decimal | None = None
    target_reference: str | None = None
    variance_pct: Decimal | None = None
    plausibility_passed: bool


def _to_decimal(raw: Any, *, field_name: str) -> Decimal:
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} boolean olamaz; sayısal değer bekleniyor.")
    if isinstance(raw, Decimal):
        return raw
    try:
        return Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} geçerli Decimal değere dönüştürülemedi: {raw!r}") from exc


def build_kpi_card(
    result: ExecutionResult,
    *,
    metric: MetricDefinition,
    unit: str,
    value_column: str | None = None,
    domain_rules: Mapping[str, ColumnDomainRule] | None = None,
    allow_negative: bool = False,
    target_value: Decimal | int | float | str | None = None,
    target_reference: str | None = None,
) -> KPICard:
    """Build a ``KPICard`` from an execution row without ever fabricating missing targets."""
    if not unit.strip() or unit.strip().lower() == "unknown":
        raise ValueError("KPI kartı için geçerli ve bilinen bir birim gereklidir.")
    if not result.rows:
        raise ValueError("Boş sonuç kümesinden KPI kartı oluşturulamaz.")

    if value_column is None:
        if len(result.columns) != 1:
            raise ValueError("Birden fazla sütun içeren sonuçlarda value_column belirtilmelidir.")
        col_idx = 0
        resolved_col = result.columns[0]
    else:
        lowered = [c.lower() for c in result.columns]
        if value_column.lower() not in lowered:
            raise ValueError(f"Hedef KPI sütunu sonuçlarda bulunamadı: {value_column}")
        col_idx = lowered.index(value_column.lower())
        resolved_col = result.columns[col_idx]

    rules = (
        domain_rules
        if domain_rules is not None
        else {
            resolved_col: ColumnDomainRule(
                column_name=resolved_col,
                unit=unit,
                allow_negative=allow_negative,
            )
        }
    )
    plausibility = check_result_plausibility(result, domain_rules=rules)
    if not plausibility.passed:
        raise ValueError(f"KPI sonuç tutarlılık kontrolünden geçemedi: {plausibility.reason}")

    raw_val = result.rows[0][col_idx]
    if raw_val is None:
        raise ValueError("KPI değeri NULL olamaz.")
    actual_dec = _to_decimal(raw_val, field_name="actual_value")

    if target_value is None:
        if target_reference is not None:
            raise ValueError("target_value olmadan yalnız target_reference verilemez.")
        resolved_target: Decimal | None = None
        resolved_ref: str | None = None
        has_target = False
        variance_pct: Decimal | None = None
    else:
        if target_reference is None or not target_reference.strip():
            raise ValueError("Her KPI hedefi açık bir target_reference kaynağına sahip olmalıdır.")
        resolved_target = _to_decimal(target_value, field_name="target_value")
        resolved_ref = target_reference.strip()
        has_target = True
        if resolved_target == Decimal("0"):
            variance_pct = None
        else:
            variance_pct = (
                ((actual_dec - resolved_target) / abs(resolved_target)) * Decimal("100")
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return KPICard(
        metric_id=metric.metric_id,
        metric_name=metric.name,
        metric_version=metric.version,
        actual_value=actual_dec,
        formatted_value=format_tr_number(actual_dec),
        unit=unit,
        has_target=has_target,
        target_value=resolved_target,
        target_reference=resolved_ref,
        variance_pct=variance_pct,
        plausibility_passed=True,
    )


__all__ = [
    "KPICard",
    "build_kpi_card",
]
