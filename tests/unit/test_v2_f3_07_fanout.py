"""Tests for V2/F3.07 fan-out and independent multi-fact double-counting detection."""

from __future__ import annotations

from backend.sql_validator import detect_fanout_and_double_count


def test_v2_t_f3_07_01_pre_aggregated_fact_ctes_pass_cleanly() -> None:
    """V2-T-F3.07-01: Pre-aggregating independent fact tables in CTEs passes without fanout risk."""
    sql = (
        "WITH s AS (SELECT customer_id, SUM(amount) AS total_sales FROM sales.orders GROUP BY customer_id), "
        "p AS (SELECT customer_id, SUM(paid) AS total_paid FROM finance.payments GROUP BY customer_id) "
        "SELECT s.customer_id, s.total_sales, p.total_paid FROM s JOIN p ON s.customer_id = p.customer_id"
    )
    ev = detect_fanout_and_double_count(
        sql,
        fact_tables=("sales.orders", "finance.payments"),
    )
    assert ev.passed is True
    assert ev.has_double_count_risk is False
    assert set(ev.pre_aggregated_ctes) == {"s", "p"}


def test_v2_t_f3_07_02_direct_unaggregated_two_fact_join_fails() -> None:
    """V2-T-F3.07-02: Directly joining two unaggregated fact tables raises double-count risk."""
    sql = (
        "SELECT SUM(o.amount), SUM(p.paid) "
        "FROM sales.orders o JOIN finance.payments p ON o.customer_id = p.customer_id"
    )
    ev = detect_fanout_and_double_count(
        sql,
        fact_tables=("sales.orders", "finance.payments"),
    )
    assert ev.passed is False
    assert ev.has_double_count_risk is True
