"""Tests for V2/F3.10 synthetic counterexample SQL testing."""

from __future__ import annotations

import pytest

from backend.core import SecurityViolation
from benchmarks.counterexamples import SyntheticDbVariant, find_counterexamples


def _orders_variants() -> tuple[SyntheticDbVariant, ...]:
    ddl = (
        "CREATE TABLE customers (id INTEGER PRIMARY KEY, city TEXT)",
        "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, amount REAL)",
    )
    return (
        SyntheticDbVariant(
            fixture_id="fx-baseline",
            variant_kind="baseline",
            ddl=ddl,
            seed_sql=(
                "INSERT INTO customers VALUES (1, 'Ankara'), (2, 'Izmir')",
                "INSERT INTO orders VALUES (1, 1, 100.0), (2, 2, 250.0)",
            ),
        ),
        SyntheticDbVariant(
            fixture_id="fx-null-trap",
            variant_kind="null_trap",
            ddl=ddl,
            seed_sql=(
                "INSERT INTO customers VALUES (1, 'Ankara'), (2, NULL)",
                "INSERT INTO orders VALUES (1, 1, 100.0), (2, 2, 250.0)",
            ),
        ),
        SyntheticDbVariant(
            fixture_id="fx-duplicate",
            variant_kind="duplicate",
            ddl=ddl,
            seed_sql=(
                "INSERT INTO customers VALUES (1, 'Ankara')",
                "INSERT INTO orders VALUES (1, 1, 100.0), (2, 1, 100.0)",
            ),
        ),
    )


def test_v2_t_f3_10_01_finds_distinguishing_counterexample_fixture() -> None:
    """V2-T-F3.10-01: Synthetic NULL-trap variant distinguishes COUNT(*) from COUNT(city)."""
    suite = find_counterexamples(
        "SELECT COUNT(*) FROM customers",
        "SELECT COUNT(city) FROM customers",
        variants=_orders_variants(),
    )
    assert suite.verdict == "DIFFERENT"
    assert suite.general_equivalence_proven is False
    assert suite.distinguishing_fixture is not None
    assert suite.distinguishing_fixture.fixture_id == "fx-null-trap"
    assert suite.distinguishing_fixture.variant_kind == "null_trap"


def test_v2_t_f3_10_02_single_or_fixed_db_equality_never_claims_general_equivalence() -> None:
    """V2-T-F3.10-02: Equality on a single DB or fixture set never sets general_equivalence_proven."""
    baseline_only = (_orders_variants()[0],)
    suite = find_counterexamples(
        "SELECT COUNT(*) FROM customers",
        "SELECT COUNT(city) FROM customers",
        variants=baseline_only,
    )
    assert suite.verdict == "INDISTINGUISHABLE_ON_FIXTURES"
    assert suite.general_equivalence_proven is False

    non_memory = SyntheticDbVariant(
        fixture_id="fx-prod",
        variant_kind="baseline",
        ddl=("CREATE TABLE t (id INTEGER)",),
        target_dsn="postgresql://prod:5432/db",
    )
    with pytest.raises(SecurityViolation):
        find_counterexamples("SELECT 1", "SELECT 1", variants=(non_memory,))
