"""Tests for V2/F7.04 Turkish entity reference resolution."""

from __future__ import annotations

from backend.turkish_nlp import AntecedentCandidate, resolve_entity_reference


def test_v2_t_f7_04_01_binds_bu_bayi_to_single_matching_antecedent() -> None:
    """V2-T-F7.04-01: 'bu bayi' binds accurately to the most recent matching dealer entity."""
    antecedents = (
        AntecedentCandidate(entity_id="d-42", entity_type="bayi", label="Kadıköy Şubesi", turn_distance=1),
        AntecedentCandidate(entity_id="p-7", entity_type="ürün", label="Laptop X", turn_distance=0),
    )

    res = resolve_entity_reference("Bu bayinin toplam satışını göster.", antecedents)
    assert res.ambiguous is False
    assert res.resolved_entity_id == "d-42"
    assert res.resolved_label == "Kadıköy Şubesi"


def test_v2_t_f7_04_02_multiple_competing_dealers_triggers_clarification() -> None:
    """V2-T-F7.04-02: Multiple recent matching dealers require user clarification."""
    antecedents = (
        AntecedentCandidate(entity_id="d-1", entity_type="bayi", label="Kadıköy", turn_distance=1),
        AntecedentCandidate(entity_id="d-2", entity_type="bayi", label="Beşiktaş", turn_distance=1),
    )

    res = resolve_entity_reference("Bu bayinin geçen ay cirosu ne kadar?", antecedents)
    assert res.ambiguous is True
    assert res.resolved_entity_id is None
    assert set(res.candidate_labels) == {"Kadıköy", "Beşiktaş"}
