"""Timezone-aware time-series alignment preserving missing gaps as None (missing != 0) (V2/F9.05)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import Field

from backend.core import Contract, ExecutionResult

PeriodGranularity = Literal["day", "month", "quarter", "year"]


class TimeSeriesPoint(Contract):
    """Single aligned period observation; missing periods stay ``value=None``."""

    period_label: str = Field(min_length=1)
    period_start: date
    value: Decimal | None = None
    is_missing: bool


class TimeSeriesSpec(Contract):
    """Chronologically aligned time-series container never zero-filling gaps."""

    time_column: str = Field(min_length=1)
    value_column: str = Field(min_length=1)
    granularity: PeriodGranularity
    timezone: str = Field(min_length=1)
    points: tuple[TimeSeriesPoint, ...]
    missing_count: int = Field(ge=0)
    missing_filled_with_zero: Literal[False] = False


def _parse_period_date(raw: Any, tz_name: str) -> date:
    if isinstance(raw, datetime):
        tz = ZoneInfo(tz_name)
        dt = raw.replace(tzinfo=UTC) if raw.tzinfo is None else raw
        return dt.astimezone(tz).date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        if len(s) == 7 and s[4] == "-":
            return date.fromisoformat(f"{s}-01")
        if len(s) == 4 and s.isdigit():
            return date(int(s), 1, 1)
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            parsed_dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return parsed_dt.astimezone(ZoneInfo(tz_name)).date()
    raise ValueError(f"Zaman dönemi ayrıştırılamadı: {raw!r}")


def _bucket_start(d: date, granularity: PeriodGranularity) -> date:
    if granularity == "day":
        return d
    if granularity == "month":
        return date(d.year, d.month, 1)
    if granularity == "quarter":
        q_month = ((d.month - 1) // 3) * 3 + 1
        return date(d.year, q_month, 1)
    return date(d.year, 1, 1)


def _next_bucket(d: date, granularity: PeriodGranularity) -> date:
    if granularity == "day":
        return d + timedelta(days=1)
    if granularity == "month":
        if d.month == 12:
            return date(d.year + 1, 1, 1)
        return date(d.year, d.month + 1, 1)
    if granularity == "quarter":
        m = d.month + 3
        if m > 12:
            return date(d.year + 1, m - 12, 1)
        return date(d.year, m, 1)
    return date(d.year + 1, 1, 1)


def _format_period_label(d: date, granularity: PeriodGranularity) -> str:
    if granularity == "day":
        return d.isoformat()
    if granularity == "month":
        return f"{d.year:04d}-{d.month:02d}"
    if granularity == "quarter":
        q = ((d.month - 1) // 3) + 1
        return f"{d.year:04d}-Q{q}"
    return f"{d.year:04d}"


def _to_decimal(raw: Any) -> Decimal:
    if isinstance(raw, bool):
        raise ValueError("Zaman serisi değeri boolean olamaz.")
    if isinstance(raw, Decimal):
        return raw
    try:
        return Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"Geçersiz sayısal zaman serisi değeri: {raw!r}") from exc


def align_time_series(
    result: ExecutionResult,
    *,
    time_column: str,
    value_column: str,
    granularity: PeriodGranularity = "month",
    timezone: str = "UTC",
) -> TimeSeriesSpec:
    """Align observed periods onto a continuous grid while marking missing gaps ``None``."""
    ZoneInfo(timezone)  # Validate timezone upfront
    cols_lower = [c.lower() for c in result.columns]
    if time_column.lower() not in cols_lower or value_column.lower() not in cols_lower:
        raise ValueError("Zaman veya değer sütunu sonuçlarda bulunamadı.")

    t_idx = cols_lower.index(time_column.lower())
    v_idx = cols_lower.index(value_column.lower())

    observed: dict[date, Decimal] = {}
    for row in result.rows:
        if row[t_idx] is None:
            continue
        bucket = _bucket_start(_parse_period_date(row[t_idx], timezone), granularity)
        if row[v_idx] is None:
            continue
        observed[bucket] = observed.get(bucket, Decimal("0")) + _to_decimal(row[v_idx])

    if not observed:
        return TimeSeriesSpec(
            time_column=time_column,
            value_column=value_column,
            granularity=granularity,
            timezone=timezone,
            points=(),
            missing_count=0,
            missing_filled_with_zero=False,
        )

    cur = min(observed)
    end = max(observed)
    points: list[TimeSeriesPoint] = []
    missing_count = 0

    while cur <= end:
        val = observed.get(cur)
        is_missing = val is None
        if is_missing:
            missing_count += 1
        points.append(
            TimeSeriesPoint(
                period_label=_format_period_label(cur, granularity),
                period_start=cur,
                value=val,
                is_missing=is_missing,
            )
        )
        cur = _next_bucket(cur, granularity)

    return TimeSeriesSpec(
        time_column=time_column,
        value_column=value_column,
        granularity=granularity,
        timezone=timezone,
        points=tuple(points),
        missing_count=missing_count,
        missing_filled_with_zero=False,
    )


__all__ = [
    "PeriodGranularity",
    "TimeSeriesPoint",
    "TimeSeriesSpec",
    "align_time_series",
]
