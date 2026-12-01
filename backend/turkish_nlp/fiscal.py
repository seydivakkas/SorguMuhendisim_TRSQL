"""Tenant-aware fiscal calendar and DST-safe half-open interval resolver (V2/F4.07)."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class CalendarSpec(Contract):
    """Fiscal calendar configuration per tenant with non-January start support."""

    tenant_id: str = Field(min_length=1)
    timezone: str = "Europe/Istanbul"
    fiscal_year_start_month: int = Field(default=1, ge=1, le=12)

    @field_validator("timezone")
    @classmethod
    def _validate_tz(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Geçersiz saat dilimi: {value}") from exc
        return value


class FiscalPeriod(Contract):
    """Half-open ``[start, end)`` fiscal interval in the tenant's timezone."""

    fiscal_year: int
    quarter: int | None = None
    start: datetime
    end: datetime
    ambiguous_dst: bool = False


def _add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    zero_based = (year * 12 + (month - 1)) + delta
    new_year, new_month_zero = divmod(zero_based, 12)
    return new_year, new_month_zero + 1


def resolve_fiscal_year_bounds(spec: CalendarSpec, fiscal_year: int) -> FiscalPeriod:
    """Resolve ``[start, end)`` bounds for ``fiscal_year`` in ``spec.timezone``."""
    tz = ZoneInfo(spec.timezone)
    start_month = spec.fiscal_year_start_month
    start = datetime(fiscal_year, start_month, 1, 0, 0, tzinfo=tz)
    end = datetime(fiscal_year + 1, start_month, 1, 0, 0, tzinfo=tz)
    return FiscalPeriod(fiscal_year=fiscal_year, start=start, end=end)


def resolve_fiscal_quarter_bounds(
    spec: CalendarSpec,
    fiscal_year: int,
    quarter: int,
) -> FiscalPeriod:
    """Resolve ``[start, end)`` bounds for fiscal ``quarter`` (1..4)."""
    if quarter not in (1, 2, 3, 4):
        raise ConfigError(f"Geçersiz mali çeyrek: {quarter} (1-4 beklenir)")
    tz = ZoneInfo(spec.timezone)
    q_start_y, q_start_m = _add_months(fiscal_year, spec.fiscal_year_start_month, (quarter - 1) * 3)
    q_end_y, q_end_m = _add_months(fiscal_year, spec.fiscal_year_start_month, quarter * 3)
    start = datetime(q_start_y, q_start_m, 1, 0, 0, tzinfo=tz)
    end = datetime(q_end_y, q_end_m, 1, 0, 0, tzinfo=tz)
    return FiscalPeriod(fiscal_year=fiscal_year, quarter=quarter, start=start, end=end)


def resolve_local_datetime(spec: CalendarSpec, naive_local: datetime) -> tuple[datetime, bool]:
    """Attach ``spec.timezone`` to ``naive_local``, rejecting gaps and flagging DST folds."""
    if naive_local.tzinfo is not None:
        tz = ZoneInfo(spec.timezone)
        return naive_local.astimezone(tz), False

    tz = ZoneInfo(spec.timezone)
    dt_fold0 = naive_local.replace(tzinfo=tz, fold=0)
    dt_fold1 = naive_local.replace(tzinfo=tz, fold=1)

    # Round-trip through UTC to detect nonexistent spring-forward DST gap times.
    rt0 = dt_fold0.astimezone(ZoneInfo("UTC")).astimezone(tz)
    if (
        rt0.year != naive_local.year
        or rt0.month != naive_local.month
        or rt0.day != naive_local.day
        or rt0.hour != naive_local.hour
        or rt0.minute != naive_local.minute
    ):
        raise ConfigError(
            f"Saat diliminde ({spec.timezone}) geçersiz / var olmayan DST saati: {naive_local.isoformat()}"
        )

    ambiguous = dt_fold0.utcoffset() != dt_fold1.utcoffset()
    return dt_fold0, ambiguous


__all__ = [
    "CalendarSpec",
    "FiscalPeriod",
    "resolve_fiscal_quarter_bounds",
    "resolve_fiscal_year_bounds",
    "resolve_local_datetime",
]
