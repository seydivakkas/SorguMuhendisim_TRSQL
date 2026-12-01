"""Security tests for V2/F8.03 ABAC policy engine."""

from __future__ import annotations

import pytest

from backend.auth import AbacPolicyEngine, AbacRequest, AbacRule

pytestmark = pytest.mark.security


def test_v2_t_f8_03_01_missing_attribute_fails_closed() -> None:
    """V2-T-F8.03-01: Missing subject/resource/environment attribute always denies access."""
    rules = (
        AbacRule(
            rule_id="allow-same-dept",
            effect="allow",
            actions=("query",),
            required_env_attrs={"network": "internal"},
            require_same_attr=(("department", "department"),),
        ),
    )
    engine = AbacPolicyEngine(rules)

    valid = AbacRequest(
        subject={"department": "finance"},
        resource={"department": "finance"},
        action="query",
        environment={"network": "internal"},
    )
    assert engine.evaluate(valid).permitted is True

    missing_resource_dept = AbacRequest(
        subject={"department": "finance"},
        resource={},
        action="query",
        environment={"network": "internal"},
    )
    decision = engine.evaluate(missing_resource_dept, required_resource_keys=("department",))
    assert decision.permitted is False

    missing_env = AbacRequest(
        subject={"department": "finance"},
        resource={"department": "finance"},
        action="query",
        environment={},
    )
    assert engine.evaluate(missing_env).permitted is False


def test_v2_t_f8_03_02_explicit_deny_overrides_matching_allow() -> None:
    """V2-T-F8.03-02: Explicit deny always overrides even when an allow rule matches."""
    rules = (
        AbacRule(
            rule_id="allow-finance-query",
            effect="allow",
            actions=("query",),
            required_subject_attrs={"role": "analyst"},
            require_same_attr=(("tenant_id", "tenant_id"),),
        ),
        AbacRule(
            rule_id="deny-restricted-classification",
            effect="deny",
            actions=("*",),
            required_resource_attrs={"classification": "restricted"},
        ),
    )
    engine = AbacPolicyEngine(rules)

    req = AbacRequest(
        subject={"role": "analyst", "tenant_id": "t-1"},
        resource={"tenant_id": "t-1", "classification": "restricted"},
        action="query",
        environment={},
    )
    decision = engine.evaluate(req)
    assert decision.permitted is False
    assert decision.matched_rule_ids == ("deny-restricted-classification",)
