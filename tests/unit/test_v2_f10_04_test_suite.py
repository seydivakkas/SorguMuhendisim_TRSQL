"""Tests for V2/F10.04 multi-DB Test Suite Accuracy and accidental-equivalence rejection."""

from __future__ import annotations

from benchmarks.counterexamples import SyntheticDbVariant
from benchmarks.test_suite import evaluate_synthetic_test_suite


def _variants() -> tuple[SyntheticDbVariant, ...]:
    ddl = ("CREATE TABLE orders (id INTEGER PRIMARY KEY, city TEXT, amount REAL)",)
    return (
        SyntheticDbVariant(
            fixture_id="v1-base",
            variant_kind="baseline",
            ddl=ddl,
            seed_sql=("INSERT INTO orders VALUES (1, 'Ankara', 100), (2, 'Izmir', 200)",),
        ),
        SyntheticDbVariant(
            fixture_id="v2-null-city",
            variant_kind="null_trap",
            ddl=ddl,
            seed_sql=("INSERT INTO orders VALUES (1, 'Ankara', 100), (2, NULL, 200)",),
        ),
    )


def test_v2_t_f10_04_01_different_sql_same_semantics_passes_all_variants() -> None:
    """V2-T-F10.04-01: Syntactically different SQL with identical semantics passes across >=2 DBs."""
    res = evaluate_synthetic_test_suite(
        "SELECT SUM(amount) FROM orders",
        "SELECT TOTAL(amount) FROM orders WHERE id IS NOT NULL",
        variants=_variants(),
    )
    assert res.passed is True
    assert res.variants_tested == 2
    assert res.variants_passed == 2
    assert res.accidental_single_db_rejected is False


def test_v2_t_f10_04_02_single_db_accidental_equivalence_fails() -> None:
    """V2-T-F10.04-02: Single DB coincidence fails min_variants=2 AND trap variant catches bug."""
    single_only = (_variants()[0],)
    single_res = evaluate_synthetic_test_suite(
        "SELECT COUNT(*) FROM orders",
        "SELECT COUNT(city) FROM orders",
        variants=single_only,
    )
    assert single_res.passed is False
    assert single_res.accidental_single_db_rejected is True

    multi_res = evaluate_synthetic_test_suite(
        "SELECT COUNT(*) FROM orders",
        "SELECT COUNT(city) FROM orders",
        variants=_variants(),
    )
    assert multi_res.passed is False
    assert multi_res.distinguishing_variant_id == "v2-null-city"
