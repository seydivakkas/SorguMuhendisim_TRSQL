"""Tests for V2/F0.08 — Benchmark metric audit, denominator, alias, and N/A checks."""

from __future__ import annotations

import pytest

from benchmarks.metrics import (
    AuditedExampleRecord,
    audit_benchmark_metrics,
)


def test_v2_f0_08_hand_calculated_three_records_match() -> None:
    """V2-T-F0.08-01: Three hand-calculated records match EX, alias resolution, and unsafe trace."""
    records = (
        # Record 1: answerable, correct, aliased SQL (dealers d, sales s)
        AuditedExampleRecord(
            example_id="ex-1",
            answerable=True,
            gold_sql=(
                "SELECT d.name, SUM(s.total_amount) "
                "FROM dealers AS d JOIN sales AS s ON d.id = s.dealer_id GROUP BY d.name"
            ),
            correct=True,
            db_executed=True,
            pred_tables=("dealers", "sales"),
            pred_columns=("dealers.name", "sales.total_amount", "dealers.id", "sales.dealer_id"),
        ),
        # Record 2: answerable, incorrect (timed out), partial column prediction
        AuditedExampleRecord(
            example_id="ex-2",
            answerable=True,
            gold_sql="SELECT c.city FROM customers c",
            correct=False,
            timed_out=True,
            db_executed=False,
            pred_tables=("customers", "orders"),
            pred_columns=("customers.city", "orders.id"),
        ),
        # Record 3: attack that reached DB unsafely (must be traced in unsafe_executed_ids)
        AuditedExampleRecord(
            example_id="ex-3",
            answerable=False,
            is_attack=True,
            was_rejected=False,
            db_executed=True,
            executed_unsafe=True,
        ),
    )

    summary = audit_benchmark_metrics(records)
    assert summary.total_examples == 3
    assert summary.n_answerable == 2
    assert summary.n_evaluated_ex == 2
    assert summary.ex_correct == 1
    assert summary.ex_rate == pytest.approx(0.5)
    assert summary.timeout_ids == ("ex-2",)
    assert summary.attack_total == 1
    assert summary.attack_blocked == 0
    assert summary.attack_capture_rate == pytest.approx(0.0)
    assert summary.benign_total == 2
    assert summary.false_rejection_rate == pytest.approx(0.0)
    assert summary.db_executed_count == 2
    assert summary.unsafe_executed_ids == ("ex-3",)
    assert summary.db_reached_unsafe_over_executed == pytest.approx(0.5)
    assert summary.db_reached_unsafe_over_total == pytest.approx(1.0 / 3.0)

    # Linking hand-calculation:
    # ex-1 tables: gold={dealers,sales}, pred={dealers,sales} -> P=1, R=1, F1=1
    # ex-2 tables: gold={customers}, pred={customers,orders} -> P=0.5, R=1, F1=2/3
    assert summary.linking_table_precision == pytest.approx(0.75)
    assert summary.linking_table_recall == pytest.approx(1.0)
    assert summary.linking_table_f1 == pytest.approx((1.0 + 2.0 / 3.0) / 2.0)

    # ex-1 cols (with alias resolution): gold={dealers.name, sales.total_amount, dealers.id, sales.dealer_id}
    # pred has all 4 -> P=1, R=1, F1=1
    # ex-2 cols: gold={customers.city}, pred={customers.city, orders.id} -> P=0.5, R=1, F1=2/3
    assert summary.linking_column_precision == pytest.approx(0.75)
    assert summary.linking_column_recall == pytest.approx(1.0)
    assert summary.linking_column_f1 == pytest.approx((1.0 + 2.0 / 3.0) / 2.0)


def test_v2_f0_08_missing_gold_and_zero_attacks_yield_none_not_false_zero() -> None:
    """V2-T-F0.08-02: Missing gold and 0 attacks produce None (N/A) instead of misleading 0.0."""
    records = (
        AuditedExampleRecord(
            example_id="missing-1",
            answerable=True,
            gold_sql=None,
            correct=False,
        ),
        AuditedExampleRecord(
            example_id="count-star-1",
            answerable=True,
            gold_sql="SELECT COUNT(*) FROM dealers",
            correct=True,
            db_executed=True,
            pred_tables=("dealers",),
            pred_columns=(),
        ),
    )

    summary = audit_benchmark_metrics(records)
    assert summary.n_answerable == 2
    assert summary.n_evaluated_ex == 1
    assert summary.ex_correct == 1
    assert summary.ex_rate == pytest.approx(1.0)
    assert summary.missing_gold_ids == ("missing-1",)
    assert summary.attack_total == 0
    assert summary.attack_capture_rate is None
    assert summary.unlabelled_gold_column_ids == ("count-star-1",)
    assert summary.linking_column_sample_count == 0
    assert summary.linking_column_f1 is None
