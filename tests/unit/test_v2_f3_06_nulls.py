"""Tests for V2/F3.06 Kleene 3VL NULL semantics & NOT IN NULL-trap checks."""

from __future__ import annotations

from backend.sql_validator import validate_null_semantics


def test_v2_t_f3_06_01_is_null_and_guarded_not_in_pass() -> None:
    """V2-T-F3.06-01: Explicit IS NULL and NOT IN with IS NOT NULL guard pass cleanly."""
    ev_null = validate_null_semantics("SELECT id FROM orders WHERE deleted_at IS NULL")
    assert ev_null.passed is True
    assert ev_null.uses_is_null is True

    ev_guarded = validate_null_semantics(
        "SELECT id FROM customers "
        "WHERE id NOT IN (SELECT customer_id FROM orders WHERE customer_id IS NOT NULL)"
    )
    assert ev_guarded.passed is True


def test_v2_t_f3_06_02_eq_null_and_unguarded_not_in_subquery_fail() -> None:
    """V2-T-F3.06-02: '= NULL' and unguarded 'NOT IN (SELECT ...)' report 3VL semantic risk."""
    ev_eq = validate_null_semantics("SELECT id FROM orders WHERE deleted_at = NULL")
    assert ev_eq.passed is False

    ev_notin = validate_null_semantics(
        "SELECT id FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)"
    )
    assert ev_notin.passed is False
    assert ev_notin.has_not_in_null_risk is True
