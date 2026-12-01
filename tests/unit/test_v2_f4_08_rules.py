"""Tests for V2/F4.08 — Versioned business rules and equal-precedence conflict abstention."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.knowledge_base import (
    RuleVersion,
    VersionedRuleStore,
    compute_rule_source_hash,
)


def _rule(
    *,
    rule_id: str,
    version: int,
    definition: str,
    sql_fragment: str,
    effective_from: datetime,
    effective_to: datetime | None = None,
    precedence: int = 1,
    approved: bool = True,
) -> RuleVersion:
    digest = compute_rule_source_hash(
        tenant_id="t-demo",
        rule_id=rule_id,
        version=version,
        term="geçerli sipariş",
        definition=definition,
        sql_fragment=sql_fragment,
        scope="sales",
    )
    return RuleVersion(
        tenant_id="t-demo",
        rule_id=rule_id,
        version=version,
        term="geçerli sipariş",
        definition=definition,
        sql_fragment=sql_fragment,
        scope="sales",
        precedence=precedence,
        effective_from=effective_from,
        effective_to=effective_to,
        approved=approved,
        source_hash=digest,
    )


def test_v2_f4_08_selects_active_period_approved_rule() -> None:
    """V2-T-F4.08-01: Active-period approved rule is selected while unapproved/expired rules are ignored."""
    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    t2 = datetime(2026, 6, 1, tzinfo=UTC)
    r1 = _rule(
        rule_id="R-001",
        version=1,
        definition="eski tanım",
        sql_fragment="sales.status <> 'cancelled'",
        effective_from=t1,
        effective_to=t2,
    )
    r2 = _rule(
        rule_id="R-001",
        version=2,
        definition="yeni tanım",
        sql_fragment="sales.status = 'completed'",
        effective_from=t2,
    )
    store = VersionedRuleStore([r1, r2])

    res1 = store.resolve(
        tenant_id="t-demo", term="Geçerli Sipariş", as_of=datetime(2026, 3, 1, tzinfo=UTC), scope="sales"
    )
    assert res1.conflict is False
    assert res1.active_rule is not None and res1.active_rule.version == 1

    res2 = store.resolve(tenant_id="t-demo", term="Geçerli Sipariş", as_of=t2, scope="sales")
    assert res2.conflict is False
    assert res2.active_rule is not None and res2.active_rule.version == 2


def test_v2_f4_08_conflicting_equal_precedence_approved_rules_abstain() -> None:
    """V2-T-F4.08-02: Equal-precedence approved rules with differing SQL trigger conflict."""
    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    ra = _rule(
        rule_id="R-A",
        version=1,
        definition="tanım A",
        sql_fragment="sales.status <> 'cancelled'",
        effective_from=t1,
        precedence=10,
    )
    rb = _rule(
        rule_id="R-B",
        version=1,
        definition="tanım B",
        sql_fragment="sales.status = 'completed'",
        effective_from=t1,
        precedence=10,
    )
    store = VersionedRuleStore([ra, rb])

    res = store.resolve(
        tenant_id="t-demo", term="geçerli sipariş", as_of=datetime(2026, 4, 1, tzinfo=UTC), scope="sales"
    )
    assert res.conflict is True
    assert res.active_rule is None
    assert len(res.conflicting_rules) == 2
    assert res.clarification_prompt is not None
