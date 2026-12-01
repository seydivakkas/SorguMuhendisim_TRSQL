"""Policy-based statistical disclosure & PII inference guard (V2/F8.06)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import sqlglot
from pydantic import Field
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core.contracts import Contract, Dialect


class DisclosurePolicy(Contract):
    """Policy thresholds for minimum group size and sequential differencing resistance."""

    min_group_size: int = Field(default=5, ge=2)
    max_repeated_differencing_queries: int = Field(default=2, ge=1)
    restricted_columns: tuple[str, ...] = ()


class DisclosureDecision(Contract):
    """Outcome of policy-based disclosure and small-cell inference review."""

    permitted: bool
    reason: str
    min_group_size_required: int
    observed_min_group_size: int | None = None
    differencing_risk: bool = False


class DisclosureGuard:
    """Enforces small-group suppression and repeated differencing limits (policy-based)."""

    def __init__(self, policy: DisclosurePolicy | None = None) -> None:
        self._policy = policy or DisclosurePolicy()
        self._filter_history: dict[tuple[str, str, str], list[frozenset[str]]] = {}

    def check_query_and_groups(
        self,
        *,
        tenant_id: str,
        user_id: str,
        sql: str,
        dialect: Dialect = Dialect.POSTGRES,
        group_counts: Sequence[int] | None = None,
        filter_signature: Mapping[str, str] | None = None,
    ) -> DisclosureDecision:
        """Validate SQL projection/filters and group sizes against disclosure policy."""
        restricted = {c.strip().lower() for c in self._policy.restricted_columns if c.strip()}
        try:
            trees = [s for s in sqlglot.parse(sql, read=dialect.value) if s is not None]
        except (ParseError, TokenError):
            return DisclosureDecision(
                permitted=False,
                reason="Sorgu ifşaat denetimi için ayrıştırılamadı.",
                min_group_size_required=self._policy.min_group_size,
            )

        if len(trees) != 1:
            return DisclosureDecision(
                permitted=False,
                reason="Tek sorgu dışında yapı kabul edilmez.",
                min_group_size_required=self._policy.min_group_size,
            )

        tree = trees[0]
        if restricted:
            for col in tree.find_all(exp.Column):
                q = f"{col.table}.{col.name}".lower() if col.table else col.name.lower()
                if col.name.lower() in restricted or q in restricted:
                    return DisclosureDecision(
                        permitted=False,
                        reason="Kısıtlı/hassas sütun doğrudan veya dolaylı ifşa riski taşıyor.",
                        min_group_size_required=self._policy.min_group_size,
                    )

        if group_counts is not None:
            if not group_counts:
                return DisclosureDecision(
                    permitted=True,
                    reason="Boş sonuç kümesi; küçük grup ihlali yok.",
                    min_group_size_required=self._policy.min_group_size,
                )
            min_observed = min(group_counts)
            if min_observed < self._policy.min_group_size:
                return DisclosureDecision(
                    permitted=False,
                    reason=(
                        f"Minimum grup boyutu ihlali ({min_observed} < "
                        f"{self._policy.min_group_size}); tekil kişi çıkarımı engellendi."
                    ),
                    min_group_size_required=self._policy.min_group_size,
                    observed_min_group_size=min_observed,
                )
        else:
            min_observed = None

        if filter_signature is not None:
            sig_set = frozenset(f"{k.lower()}={v}" for k, v in filter_signature.items())
            group_key = "|".join(sorted(k.lower() for k in filter_signature))
            hist_key = (tenant_id, user_id, group_key)
            history = self._filter_history.setdefault(hist_key, [])
            distinct_seen = {sig for sig in history if sig != sig_set}
            history.append(sig_set)
            if len(distinct_seen) >= self._policy.max_repeated_differencing_queries:
                return DisclosureDecision(
                    permitted=False,
                    reason="Ardışık fark (differencing) sorgu dizisi tespit edildi; istek engellendi.",
                    min_group_size_required=self._policy.min_group_size,
                    observed_min_group_size=min_observed,
                    differencing_risk=True,
                )

        return DisclosureDecision(
            permitted=True,
            reason="İfşaat politikası kontrolleri geçti.",
            min_group_size_required=self._policy.min_group_size,
            observed_min_group_size=min_observed,
        )


__all__ = [
    "DisclosureDecision",
    "DisclosureGuard",
    "DisclosurePolicy",
]
