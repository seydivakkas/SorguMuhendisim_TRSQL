"""Deterministic L8 result domain, unit, and context-aware plausibility checker (V2/F3.11)."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import Field

from backend.core.contracts import Contract, ExecutionResult


class ColumnDomainRule(Contract):
    """Domain & unit policy for a single output column in an execution result."""

    column_name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    allow_negative: bool = False
    is_percentage: bool = False


class ResultCheck(Contract):
    """Plausibility validation result over materialized execution rows."""

    passed: bool
    warnings: tuple[str, ...] = ()
    violations: tuple[str, ...] = ()
    reason: str


def check_result_plausibility(
    result: ExecutionResult,
    *,
    domain_rules: Mapping[str, ColumnDomainRule],
) -> ResultCheck:
    """Validate result columns against domain units, percentage bounds, and negative sign rules."""
    norm_rules = {k.strip().lower(): v for k, v in domain_rules.items()}
    violations: list[str] = []

    for col_idx, col_name in enumerate(result.columns):
        rule = norm_rules.get(col_name.strip().lower())
        if rule is None or rule.unit.strip().lower() == "unknown":
            violations.append(f"Bilinmeyen veya tanımsız alan birimi: {col_name}")
            continue

        for row in result.rows:
            val = row[col_idx]
            if val is None or not isinstance(val, (int, float)) or isinstance(val, bool):
                continue
            if rule.is_percentage and (val < 0.0 or val > 100.0):
                violations.append(f"Geçersiz yüzde değeri ({col_name}={val}); [0, 100] aralığı dışında.")
            elif not rule.allow_negative and val < 0:
                violations.append(f"Negatif değer politikası ihlali ({col_name}={val}).")

    return ResultCheck(
        passed=not violations,
        violations=tuple(dict.fromkeys(violations)),
        reason=(
            "Sonuç değerleri birim ve alan sınırlarıyla tutarlı."
            if not violations
            else "; ".join(dict.fromkeys(violations))
        ),
    )


__all__ = [
    "ColumnDomainRule",
    "ResultCheck",
    "check_result_plausibility",
]
