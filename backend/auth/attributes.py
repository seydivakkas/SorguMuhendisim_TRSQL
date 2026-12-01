"""Attribute-Based Access Control (ABAC) engine with fail-closed defaults (V2/F8.03)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core.contracts import Contract


class AbacRequest(Contract):
    """Attribute bag describing subject, resource, action, and environment context."""

    subject: dict[str, str] = Field(default_factory=dict)
    resource: dict[str, str] = Field(default_factory=dict)
    action: str = Field(min_length=1)
    environment: dict[str, str] = Field(default_factory=dict)


class AbacRule(Contract):
    """Declarative allow/deny ABAC rule evaluated with fail-closed missing attributes."""

    rule_id: str = Field(min_length=1)
    effect: Literal["allow", "deny"]
    actions: tuple[str, ...] = Field(min_length=1)
    required_subject_attrs: dict[str, str] = Field(default_factory=dict)
    required_resource_attrs: dict[str, str] = Field(default_factory=dict)
    required_env_attrs: dict[str, str] = Field(default_factory=dict)
    require_same_attr: tuple[tuple[str, str], ...] = ()


class PolicyDecision(Contract):
    """Final ABAC evaluation outcome."""

    permitted: bool
    reason: str
    matched_rule_ids: tuple[str, ...] = ()


def _attr_equals(bag: dict[str, str], key: str, expected: str) -> bool:
    val = bag.get(key)
    return val is not None and val != "" and val == expected


def _rule_matches(rule: AbacRule, req: AbacRequest) -> bool:
    if "*" not in rule.actions and req.action not in rule.actions:
        return False
    for key, expected in rule.required_subject_attrs.items():
        if not _attr_equals(req.subject, key, expected):
            return False
    for key, expected in rule.required_resource_attrs.items():
        if not _attr_equals(req.resource, key, expected):
            return False
    for key, expected in rule.required_env_attrs.items():
        if not _attr_equals(req.environment, key, expected):
            return False
    for subj_key, res_key in rule.require_same_attr:
        subj_val = req.subject.get(subj_key)
        res_val = req.resource.get(res_key)
        if not subj_val or not res_val or subj_val != res_val:
            return False
    return True


class AbacPolicyEngine:
    """Fail-closed ABAC policy evaluator where explicit deny always overrides allow."""

    def __init__(self, rules: Sequence[AbacRule] = ()) -> None:
        self._rules = tuple(rules)

    def evaluate(
        self,
        request: AbacRequest,
        *,
        required_subject_keys: Sequence[str] = (),
        required_resource_keys: Sequence[str] = (),
        required_env_keys: Sequence[str] = (),
    ) -> PolicyDecision:
        """Evaluate ``request``; missing mandatory attributes or explicit deny rejects."""
        missing_subj = [k for k in required_subject_keys if not request.subject.get(k)]
        missing_res = [k for k in required_resource_keys if not request.resource.get(k)]
        missing_env = [k for k in required_env_keys if not request.environment.get(k)]
        if missing_subj or missing_res or missing_env:
            return PolicyDecision(
                permitted=False,
                reason="Zorunlu ABAC öznitelikleri eksik; erişim reddedildi.",
                matched_rule_ids=(),
            )

        deny_matches = [r.rule_id for r in self._rules if r.effect == "deny" and _rule_matches(r, request)]
        if deny_matches:
            return PolicyDecision(
                permitted=False,
                reason="Açık reddetme (deny) kuralı eşleşti.",
                matched_rule_ids=tuple(deny_matches),
            )

        allow_matches = [r.rule_id for r in self._rules if r.effect == "allow" and _rule_matches(r, request)]
        if allow_matches:
            return PolicyDecision(
                permitted=True,
                reason="İzin kuralı eşleşti.",
                matched_rule_ids=tuple(allow_matches),
            )

        return PolicyDecision(
            permitted=False,
            reason="Eşleşen ABAC izin kuralı bulunamadı (varsayılan ret).",
            matched_rule_ids=(),
        )


__all__ = [
    "AbacPolicyEngine",
    "AbacRequest",
    "AbacRule",
    "PolicyDecision",
]
