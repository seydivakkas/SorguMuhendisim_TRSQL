"""Security tests for V2/F8.06 policy-based PII statistical disclosure guard."""

from __future__ import annotations

import pytest

from backend.core import Dialect
from backend.policy_engine import DisclosureGuard, DisclosurePolicy

pytestmark = pytest.mark.security


def test_v2_t_f8_06_01_authorized_aggregation_above_min_group_size_passes() -> None:
    """V2-T-F8.06-01: Aggregated query whose groups all meet min_group_size is permitted."""
    guard = DisclosureGuard(
        DisclosurePolicy(
            min_group_size=5,
            max_repeated_differencing_queries=2,
            restricted_columns=("employees.tckn", "tckn"),
        )
    )
    decision = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT department, COUNT(*) AS headcount FROM employees GROUP BY department",
        dialect=Dialect.POSTGRES,
        group_counts=[12, 8, 25],
    )
    assert decision.permitted is True
    assert decision.observed_min_group_size == 8
    assert decision.differencing_risk is False


def test_v2_t_f8_06_02_small_group_restricted_col_and_differencing_rejected() -> None:
    """V2-T-F8.06-02: Small cells (<k), restricted columns, and sequential differencing fail."""
    guard = DisclosureGuard(
        DisclosurePolicy(
            min_group_size=5,
            max_repeated_differencing_queries=2,
            restricted_columns=("tckn",),
        )
    )

    small_cell = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT department, COUNT(*) FROM employees GROUP BY department",
        group_counts=[14, 2, 9],
    )
    assert small_cell.permitted is False
    assert small_cell.observed_min_group_size == 2

    restricted = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT tckn, department FROM employees",
    )
    assert restricted.permitted is False

    # Sequential filter differencing probing with changing filter values on same dimension
    d1 = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT COUNT(*) FROM employees WHERE city = 'Ankara'",
        group_counts=[20],
        filter_signature={"city": "Ankara", "band": "all"},
    )
    d2 = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT COUNT(*) FROM employees WHERE city = 'Ankara' AND role != 'intern'",
        group_counts=[19],
        filter_signature={"city": "Ankara", "band": "no_intern"},
    )
    d3 = guard.check_query_and_groups(
        tenant_id="tenant-acme",
        user_id="analyst-1",
        sql="SELECT COUNT(*) FROM employees WHERE city = 'Ankara' AND role != 'lead'",
        group_counts=[18],
        filter_signature={"city": "Ankara", "band": "no_lead"},
    )
    assert d1.permitted is True
    assert d2.permitted is True
    assert d3.permitted is False
    assert d3.differencing_risk is True
