"""Tests for V2/F5.05 dynamic context budget allocation."""

from __future__ import annotations

from backend.prompt_engine import allocate_context_budget


def test_v2_t_f5_05_01_prompt_fits_within_5120_n_ctx_keeping_mandatory_blocks() -> None:
    """V2-T-F5.05-01: Mandatory system, rules, schema, question, and output reserve fit inside 5120."""
    budget = allocate_context_budget(
        system_prompt="Yalnızca salt okunur SELECT üret.",
        mandatory_rules=("İptal edilen siparişleri hariç tut.", "Kiracı filtresi ekle."),
        schema_text="TABLE sales.orders (id INTEGER PK, amount DECIMAL, city TEXT)",
        question_text="Ankara şehri için net satış tutarı nedir?",
        optional_examples=("SELECT city, SUM(amount) FROM sales.orders GROUP BY city;",) * 3,
        n_ctx=5120,
        output_reserve_tokens=512,
    )
    assert budget.abstained is False
    assert budget.total_allocated_tokens <= 5120
    assert budget.included_examples_count == 3
    mandatory_secs = [s for s in budget.sections if s.mandatory]
    assert all(s.included for s in mandatory_secs)


def test_v2_t_f5_05_02_overflow_abstains_instead_of_truncating_mandatory_rules() -> None:
    """V2-T-F5.05-02: Overflowing mandatory rules + schema abstains rather than silent cut."""
    large_rules = ("ZORUNLU İŞ KURALI: " + ("x" * 800),)
    budget = allocate_context_budget(
        system_prompt="S" * 400,
        mandatory_rules=large_rules,
        schema_text="T" * 800,
        question_text="Toplam satış nedir?",
        optional_examples=("EX" * 50,),
        n_ctx=300,
        output_reserve_tokens=64,
    )
    assert budget.abstained is True
    assert budget.abstain_reason is not None
    assert budget.included_examples_count == 0
