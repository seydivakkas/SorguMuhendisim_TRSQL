"""Tests for V2/F7.02 Turkish follow-up delta extraction."""

from __future__ import annotations

from backend.turkish_nlp import resolve_followup_delta


def test_v2_t_f7_02_01_only_trabzon_preserves_measure_and_replaces_city() -> None:
    """V2-T-F7.02-01: 'Sadece Trabzon'dakiler' preserves measure/period and sets location=Trabzon."""
    delta = resolve_followup_delta(
        "Sadece Trabzon'dakiler",
        previous_measure="net_sales",
        previous_temporal="2026 Q1",
        previous_location="Ankara",
    )
    assert delta.needs_clarification is False
    assert delta.target_location == "Trabzon"
    loc_ops = [op for op in delta.operations if op.slot == "location"]
    assert loc_ops[0].op == "replace"
    assert loc_ops[0].value == "Trabzon"
    assert any(op.slot == "measure" and op.op == "preserve" for op in delta.operations)


def test_v2_t_f7_02_02_ambiguous_pronoun_triggers_clarification() -> None:
    """V2-T-F7.02-02: Ambiguous pronoun references ('bunun', 'ilkini') require clarification."""
    delta = resolve_followup_delta(
        "Bunun ilkini sadece getir",
        previous_measure="net_sales",
    )
    assert delta.needs_clarification is True
    assert delta.clarification_reason is not None
