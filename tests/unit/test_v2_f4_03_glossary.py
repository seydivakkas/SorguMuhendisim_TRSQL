"""Tests for V2/F4.03 — Tenant-scoped Turkish Business Glossary."""

from __future__ import annotations

from backend.knowledge_base import BusinessGlossary, GlossaryEntry


def test_v2_f4_03_resolves_net_ciro_synonym_for_tenant() -> None:
    """V2-T-F4.03-01: Approved Turkish synonym resolves to canonical target concept."""
    glossary = BusinessGlossary(
        [
            GlossaryEntry(
                tenant_id="t-demo",
                term_id="term-net-sales",
                canonical_term="net satış",
                synonyms=("net ciro", "net hasılat"),
                target_concept="net_sales@1",
                source="finance_handbook",
                approved=True,
            ),
            GlossaryEntry(
                tenant_id="t-demo",
                term_id="term-draft",
                canonical_term="tahmini ciro",
                synonyms=("net ciro",),
                target_concept="draft_metric@1",
                source="draft_notes",
                approved=False,
            ),
        ]
    )

    res = glossary.lookup("t-demo", "Net Ciro")
    assert res.ambiguous is False
    assert len(res.matches) == 1
    assert res.matches[0].target_concept == "net_sales@1"
    assert glossary.lookup("t-other", "Net Ciro").matches == ()


def test_v2_f4_03_conflicting_terms_trigger_clarification() -> None:
    """V2-T-F4.03-02: Conflicting approved concepts for the same term ask for clarification."""
    glossary = BusinessGlossary(
        [
            GlossaryEntry(
                tenant_id="t-demo",
                term_id="t1",
                canonical_term="brüt ciro",
                synonyms=("ciro",),
                target_concept="gross_revenue@1",
                source="sales_policy",
                approved=True,
            ),
            GlossaryEntry(
                tenant_id="t-demo",
                term_id="t2",
                canonical_term="net ciro",
                synonyms=("ciro",),
                target_concept="net_revenue@1",
                source="finance_policy",
                approved=True,
            ),
        ]
    )

    res = glossary.lookup("t-demo", "ciro")
    assert res.ambiguous is True
    assert len(res.matches) == 2
    assert res.clarification_prompt is not None
    assert "netleştir" in res.clarification_prompt.lower()
