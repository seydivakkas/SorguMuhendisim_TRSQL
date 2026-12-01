"""Tests for V2/F4.07 — Fiscal calendar and DST gap/fold handling."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from backend.core.errors import ConfigError
from backend.turkish_nlp import (
    CalendarSpec,
    resolve_fiscal_quarter_bounds,
    resolve_fiscal_year_bounds,
    resolve_local_datetime,
)


def test_v2_f4_07_non_january_fiscal_year_and_quarter_bounds() -> None:
    """V2-T-F4.07-01: Non-January fiscal year (April start) computes exact half-open bounds."""
    spec = CalendarSpec(tenant_id="t-corp", timezone="Europe/Istanbul", fiscal_year_start_month=4)
    fy = resolve_fiscal_year_bounds(spec, 2026)
    tz = ZoneInfo("Europe/Istanbul")
    assert fy.start == datetime(2026, 4, 1, 0, 0, tzinfo=tz)
    assert fy.end == datetime(2027, 4, 1, 0, 0, tzinfo=tz)

    q4 = resolve_fiscal_quarter_bounds(spec, 2026, 4)
    assert q4.start == datetime(2027, 1, 1, 0, 0, tzinfo=tz)
    assert q4.end == datetime(2027, 4, 1, 0, 0, tzinfo=tz)


def test_v2_f4_07_invalid_date_and_dst_ambiguity_are_surfaced() -> None:
    """V2-T-F4.07-02: Invalid DST gap raises ConfigError; fall-back fold flags ambiguity."""
    with pytest.raises(ValueError, match="Geçersiz saat dilimi"):
        CalendarSpec(tenant_id="t-bad", timezone="Mars/Olympus")

    ny_spec = CalendarSpec(tenant_id="t-ny", timezone="America/New_York", fiscal_year_start_month=1)
    # 2026-03-08 02:30 does not exist in America/New_York (spring forward gap)
    with pytest.raises(ConfigError, match="DST"):
        resolve_local_datetime(ny_spec, datetime(2026, 3, 8, 2, 30))

    # 2026-11-01 01:30 occurs twice in America/New_York (fall-back fold -> ambiguous=True)
    dt, ambiguous = resolve_local_datetime(ny_spec, datetime(2026, 11, 1, 1, 30))
    assert ambiguous is True
    assert dt.tzinfo == ZoneInfo("America/New_York")
