"""Tests for V2/F3.09 conservative SQL AST equivalence checking."""

from __future__ import annotations

from backend.sql_validator import check_sql_equivalence


def test_v2_t_f3_09_01_alias_refactors_return_proven_equivalent() -> None:
    """V2-T-F3.09-01: Queries differing only in table/column aliases return PROVEN."""
    left = "SELECT o.city AS sehir, SUM(o.amount) AS ciro FROM sales.orders o GROUP BY o.city"
    right = "SELECT ord.city AS city_name, SUM(ord.amount) AS rev FROM sales.orders ord GROUP BY ord.city"

    verdict = check_sql_equivalence(left, right)
    assert verdict.status == "PROVEN"


def test_v2_t_f3_09_02_outer_join_or_not_in_transformation_returns_unknown_not_equal() -> None:
    """V2-T-F3.09-02: Outer join predicate shift and NOT IN nuances never claim PROVEN equivalence."""
    left = "SELECT o.id FROM orders o LEFT JOIN customers c ON o.customer_id = c.id AND c.city = 'Ankara'"
    right = "SELECT o.id FROM orders o LEFT JOIN customers c ON o.customer_id = c.id WHERE c.city = 'Ankara'"

    verdict = check_sql_equivalence(left, right)
    assert verdict.status == "UNKNOWN"
