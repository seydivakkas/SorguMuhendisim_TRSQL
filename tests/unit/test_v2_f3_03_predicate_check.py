"""Tests for V2/F3.03 AST predicate consistency validation."""

from __future__ import annotations

from backend.core import ColumnRef, FilterPredicate
from backend.sql_validator import verify_predicate_consistency


def test_v2_t_f3_03_01_accepts_same_bounds_across_aliases_or_flipped_order() -> None:
    """V2-T-F3.03-01: Same filter bound with different alias and flipped comparison passes."""
    expected = (
        FilterPredicate(left=ColumnRef(table="orders", column="amount"), op=">=", right_literal=100),
        FilterPredicate(left=ColumnRef(table="orders", column="city"), op="=", right_literal="Ankara"),
    )
    ev = verify_predicate_consistency(
        "SELECT o.id FROM sales.orders o WHERE 100 <= o.amount AND o.city = 'Ankara'",
        expected_predicates=expected,
    )
    assert ev.passed is True
    assert ev.missing_predicates == ()


def test_v2_t_f3_03_02_rejects_missing_required_filter_or_reversed_operator() -> None:
    """V2-T-F3.03-02: Reversed operator or dropped mandatory filter fails verification."""
    expected = (
        FilterPredicate(left=ColumnRef(table="orders", column="amount"), op=">=", right_literal=100),
        FilterPredicate(left=ColumnRef(table="orders", column="city"), op="=", right_literal="Ankara"),
    )
    ev_reversed = verify_predicate_consistency(
        "SELECT o.id FROM sales.orders o WHERE o.amount < 100 AND o.city = 'Ankara'",
        expected_predicates=expected,
    )
    assert ev_reversed.passed is False
    assert len(ev_reversed.missing_predicates) == 1

    ev_missing = verify_predicate_consistency(
        "SELECT o.id FROM sales.orders o WHERE o.amount >= 100",
        expected_predicates=expected,
    )
    assert ev_missing.passed is False
    assert "city = ankara" in ev_missing.missing_predicates
