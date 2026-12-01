"""Versioned, effective-dated business rules with conflict abstention (V2/F4.08)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import datetime

from pydantic import Field, model_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError
from backend.knowledge_base.store import tr_casefold


def compute_rule_source_hash(
    *,
    tenant_id: str,
    rule_id: str,
    version: int,
    term: str,
    definition: str,
    sql_fragment: str | None,
    scope: str,
) -> str:
    """Compute canonical SHA-256 hash of a business rule version."""
    payload = {
        "tenant_id": tenant_id,
        "rule_id": rule_id,
        "version": version,
        "term": term,
        "definition": definition,
        "sql_fragment": sql_fragment,
        "scope": scope,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class RuleVersion(Contract):
    """Immutable, effective-dated business rule with scope and precedence."""

    tenant_id: str = Field(min_length=1)
    rule_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    term: str = Field(min_length=1)
    definition: str = Field(min_length=1)
    sql_fragment: str | None = None
    scope: str = "global"
    precedence: int = Field(default=0, ge=0)
    effective_from: datetime
    effective_to: datetime | None = None
    approved: bool = False
    source_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _validate_interval(self) -> RuleVersion:
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to tarihi effective_from tarihinden büyük olmalıdır.")
        return self

    def is_effective_at(self, moment: datetime) -> bool:
        return self.effective_from <= moment and (self.effective_to is None or moment < self.effective_to)


class RuleResolution(Contract):
    """Outcome of resolving an effective approved rule (flags equal-precedence conflicts)."""

    term: str
    active_rule: RuleVersion | None = None
    conflict: bool = False
    conflicting_rules: tuple[RuleVersion, ...] = ()
    clarification_prompt: str | None = None


class VersionedRuleStore:
    """Tenant-scoped store selecting effective approved rules and abstaining on conflicts."""

    def __init__(self, rules: Sequence[RuleVersion] = ()) -> None:
        self._rules: dict[tuple[str, str, int], RuleVersion] = {}
        for rule in rules:
            self.register(rule)

    def register(self, rule: RuleVersion) -> None:
        key = (rule.tenant_id, rule.rule_id, rule.version)
        if key in self._rules:
            raise ConfigError(
                f"İş kuralı sürümü zaten kayıtlı: {rule.tenant_id}/{rule.rule_id}@{rule.version}"
            )
        self._rules[key] = rule

    def resolve(
        self,
        *,
        tenant_id: str,
        term: str,
        as_of: datetime,
        scope: str = "global",
    ) -> RuleResolution:
        """Select highest-precedence approved rule active at ``as_of``; abstain on conflicts."""
        folded_term = tr_casefold(term.strip())
        allowed_scopes = {scope.lower(), "global"}
        candidates = [
            rule
            for (_tid, _rid, _ver), rule in sorted(self._rules.items())
            if rule.tenant_id == tenant_id
            and rule.approved
            and rule.scope.lower() in allowed_scopes
            and tr_casefold(rule.term.strip()) == folded_term
            and rule.is_effective_at(as_of)
        ]
        if not candidates:
            return RuleResolution(term=term)

        max_prec = max(r.precedence for r in candidates)
        top = [r for r in candidates if r.precedence == max_prec]
        if len(top) > 1:
            distinct_defs = {(r.definition, r.sql_fragment) for r in top}
            if len(distinct_defs) > 1:
                ids = ", ".join(f"{r.rule_id}@v{r.version}" for r in top)
                return RuleResolution(
                    term=term,
                    active_rule=None,
                    conflict=True,
                    conflicting_rules=tuple(top),
                    clarification_prompt=(
                        f"'{term}' kuralı için eş öncelikli çakışan tanımlar mevcut ({ids}); "
                        "hangisinin uygulanacağını belirtiniz."
                    ),
                )

        # Scope-specific wins over global if equal definition/precedence
        top.sort(key=lambda r: (0 if r.scope.lower() == scope.lower() else 1, -r.version))
        return RuleResolution(term=term, active_rule=top[0], conflict=False)


__all__ = [
    "RuleResolution",
    "RuleVersion",
    "VersionedRuleStore",
    "compute_rule_source_hash",
]
