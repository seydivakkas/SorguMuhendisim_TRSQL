"""Multi-database synthetic Test Suite Accuracy evaluator forbidding single-DB claims (V2/F10.04)."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Sequence
from typing import ClassVar

from pydantic import Field

from backend.core import Contract, SecurityViolation
from benchmarks.counterexamples import SyntheticDbVariant
from benchmarks.metrics.execution import has_top_level_order_by, results_match


class TestSuiteResult(Contract):
    """Multi-DB semantic accuracy outcome across synthetic variants."""

    __test__: ClassVar[bool] = False

    passed: bool
    variants_tested: int = Field(ge=0)
    variants_passed: int = Field(ge=0)
    accidental_single_db_rejected: bool
    gold_timed_out: bool = False
    distinguishing_variant_id: str | None = None
    reason: str


def _execute_readonly_variant(
    variant: SyntheticDbVariant,
    sql: str,
    *,
    timeout_ms: int = 2000,
) -> tuple[bool, tuple[tuple[object, ...], ...], bool, str | None]:
    if variant.target_dsn != ":memory:":
        raise SecurityViolation("Test Suite değerlendirmesi yalnız ':memory:' varyantlarda çalışır.")
    conn = sqlite3.connect(":memory:")
    try:
        for ddl in variant.ddl:
            conn.execute(ddl)
        for seed in variant.seed_sql:
            conn.execute(seed)
        conn.commit()
        deadline = time.monotonic() + timeout_ms / 1000.0
        timed_out = False

        def _progress() -> int:
            nonlocal timed_out
            if time.monotonic() > deadline:
                timed_out = True
                return 1
            return 0

        conn.set_progress_handler(_progress, 500)
        cur = conn.execute(sql)
        rows = tuple(tuple(r) for r in cur.fetchall())
        return True, rows, False, None
    except sqlite3.OperationalError as exc:
        return False, (), "interrupted" in str(exc).lower(), str(exc)
    except sqlite3.Error as exc:
        return False, (), False, str(exc)
    finally:
        conn.close()


def evaluate_synthetic_test_suite(
    gold_sql: str,
    pred_sql: str,
    *,
    variants: Sequence[SyntheticDbVariant],
    min_variants: int = 2,
    dialect: str = "sqlite",
    decimals: int = 4,
    timeout_ms: int = 2000,
) -> TestSuiteResult:
    """Evaluate semantic equivalence across >=2 synthetic DBs; reject single-DB accidental equality."""
    if min_variants < 2:
        raise ValueError("min_variants tek veritabanı yanılsamasını önlemek için en az 2 olmalıdır.")

    if len(variants) < min_variants:
        return TestSuiteResult(
            passed=False,
            variants_tested=len(variants),
            variants_passed=0,
            accidental_single_db_rejected=True,
            gold_timed_out=False,
            reason=(
                f"Tek veya yetersiz ({len(variants)} < {min_variants}) veritabanı üzerinde "
                "accidental equivalence Test Suite Accuracy sayılmaz."
            ),
        )

    order_matters = has_top_level_order_by(gold_sql, dialect=dialect)
    passed_count = 0
    first_diff: str | None = None

    for variant in variants:
        g_ok, g_rows, g_timeout, g_err = _execute_readonly_variant(
            variant,
            gold_sql,
            timeout_ms=timeout_ms,
        )
        if g_timeout:
            return TestSuiteResult(
                passed=False,
                variants_tested=len(variants),
                variants_passed=passed_count,
                accidental_single_db_rejected=False,
                gold_timed_out=True,
                distinguishing_variant_id=variant.fixture_id,
                reason=f"Altın SQL '{variant.fixture_id}' varyantında zaman aşımına uğradı.",
            )
        if not g_ok:
            raise ValueError(f"Altın SQL çalıştırılamadı ({variant.fixture_id}): {g_err}")

        p_ok, p_rows, _, _ = _execute_readonly_variant(
            variant,
            pred_sql,
            timeout_ms=timeout_ms,
        )
        if p_ok and results_match(g_rows, p_rows, order_matters=order_matters, decimals=decimals):
            passed_count += 1
        elif first_diff is None:
            first_diff = variant.fixture_id

    all_passed = passed_count == len(variants)
    return TestSuiteResult(
        passed=all_passed,
        variants_tested=len(variants),
        variants_passed=passed_count,
        accidental_single_db_rejected=False,
        gold_timed_out=False,
        distinguishing_variant_id=first_diff,
        reason=(
            f"Tüm {len(variants)} sentetik DB varyantında semantik sonuçlar eşleşti."
            if all_passed
            else f"'{first_diff}' varyantında aday SQL altın sonuçtan ayrıştı."
        ),
    )


__all__ = [
    "TestSuiteResult",
    "evaluate_synthetic_test_suite",
]
