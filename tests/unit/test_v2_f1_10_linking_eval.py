"""Tests for V2/F1.10 linking metric sweep & holdout leakage prevention."""

from __future__ import annotations

import pytest

from benchmarks.linking_eval import (
    LinkingGoldCase,
    evaluate_linking_cases,
    sweep_linking_thresholds,
)
from benchmarks.splits import SplitLeakageError, SplitRole


def _build_cases() -> list[LinkingGoldCase]:
    return [
        LinkingGoldCase(
            case_id="dev-1",
            split=SplitRole.DEV,
            gold_semantic_tables=("sales.customers", "sales.order_items"),
            gold_connector_tables=("sales.orders",),
            gold_columns=("sales.orders.amount",),
            candidate_table_scores={
                "sales.customers": 0.9,
                "sales.order_items": 0.85,
                "audit.logs": 0.4,
            },
            candidate_connector_tables=("sales.orders",),
            candidate_column_scores={"sales.orders.amount": 0.8, "sales.customers.notes": 0.35},
        ),
        LinkingGoldCase(
            case_id="hold-1",
            split=SplitRole.HOLDOUT,
            gold_semantic_tables=("sales.customers", "sales.order_items"),
            gold_connector_tables=("sales.orders",),
            gold_columns=("sales.orders.amount",),
            candidate_table_scores={
                "sales.customers": 0.95,
                "sales.order_items": 0.80,
                "audit.logs": 0.45,
            },
            candidate_connector_tables=("sales.orders",),
            candidate_column_scores={"sales.orders.amount": 0.88},
        ),
    ]


def test_v2_t_f1_10_01_gold_fixture_prf1_matches_manual_computation() -> None:
    """V2-T-F1.10-01: Semantic and connector tables stay separated; P/R/F1 equals exact math."""
    cases = _build_cases()
    point, unlabelled = evaluate_linking_cases([cases[0]], threshold=0.5)
    assert unlabelled == 0
    assert point.semantic_table_precision == 1.0
    assert point.semantic_table_recall == 1.0
    assert point.semantic_table_f1 == 1.0
    assert point.connector_table_f1 == 1.0
    assert point.column_micro_f1 == 1.0

    # At lower threshold=0.3, audit.logs enters predictions -> P = 2/3, R = 1.0, F1 = 0.8
    low_pt, _ = evaluate_linking_cases([cases[0]], threshold=0.3)
    assert low_pt.semantic_table_precision == round(2 / 3, 6)
    assert low_pt.semantic_table_recall == 1.0
    assert low_pt.semantic_table_f1 == 0.8


def test_v2_t_f1_10_02_holdout_tuning_raises_leakage_error() -> None:
    """V2-T-F1.10-02: Selecting thresholds using HOLDOUT split is blocked by SplitLeakageError."""
    cases = _build_cases()

    res = sweep_linking_thresholds(
        cases,
        thresholds=(0.3, 0.5, 0.8),
        tuning_split=SplitRole.DEV,
        evaluation_split=SplitRole.HOLDOUT,
    )
    assert res.selected_threshold == 0.5
    assert res.evaluated_metrics.semantic_table_f1 == 1.0

    with pytest.raises(SplitLeakageError):
        sweep_linking_thresholds(
            cases,
            tuning_split=SplitRole.HOLDOUT,
            evaluation_split=SplitRole.DEV,
        )
