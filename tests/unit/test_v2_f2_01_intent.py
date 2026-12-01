"""Tests for V2/F2.01 typed query intent representation."""

from __future__ import annotations

from backend.core import Intent, ParsedQuestion, SortDirection
from backend.query_planner import extract_intent_spec


def test_v2_t_f2_01_01_top_five_dealers_maps_ranking_and_limit_5() -> None:
    """V2-T-F2.01-01: 'İlk beş bayi' with net_sales produces RANKING + limit=5 + DESC."""
    pq = ParsedQuestion(
        original_text="Net satışa göre ilk beş bayi nedir?",
        normalized_text="net satisa gore ilk bes bayi nedir?",
        intent=Intent.RANKING,
    )
    spec = extract_intent_spec(
        pq,
        measure_hints=("net_sales",),
        dimension_hints=("dealer_name",),
    )
    assert spec.intent is Intent.RANKING
    assert spec.limit == 5
    assert spec.sort_direction is SortDirection.DESC
    assert spec.sort_criterion == "net_sales"
    assert spec.target_grain == "dealer_name"
    assert spec.needs_clarification is False


def test_v2_t_f2_01_02_missing_ranking_criterion_triggers_clarification() -> None:
    """V2-T-F2.01-02: Missing metric/sort criterion marks needs_clarification=True."""
    pq = ParsedQuestion(
        original_text="İlk beş bayi hangileri?",
        normalized_text="ilk bes bayi hangileri?",
        intent=Intent.RANKING,
    )
    spec = extract_intent_spec(pq, dimension_hints=("dealer_name",))
    assert spec.intent is Intent.RANKING
    assert spec.limit == 5
    assert spec.needs_clarification is True
    assert len(spec.clarification_reasons) >= 1
