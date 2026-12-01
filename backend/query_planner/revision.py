"""Controlled multi-turn LogicalPlanV2 revision with policy/schema freshness enforcement (V2/F7.03)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import (
    AuthorizationError,
    Contract,
    FilterNode,
    FilterPredicate,
    RelNode,
    ScopedSchemaRef,
)
from backend.query_planner.logical_plan import (
    LogicalPlanV2,
    compile_typed_logical_plan,
)


class PlanRevision(Contract):
    """Immutable plan diff preserving prior filters while requiring L6/RBAC re-approval."""

    base_plan_id: str = Field(min_length=1)
    revised_plan: LogicalPlanV2
    base_policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    current_policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    current_scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    preserved_filters: tuple[FilterPredicate, ...]
    replaced_filters: tuple[FilterPredicate, ...]
    requires_reauthorization: bool
    requires_l6_revalidation: Literal[True] = True
    diff_summary: str


def _is_temporal_predicate(pred: FilterPredicate, temporal_columns: frozenset[str]) -> bool:
    col_l = pred.left.column.strip().lower()
    if col_l in temporal_columns:
        return True
    return any(tok in col_l for tok in ("date", "month", "year", "quarter", "tarih", "ay", "yil", "donem"))


def revise_logical_plan(
    base_plan: LogicalPlanV2,
    *,
    base_policy_hash: str,
    current_policy_hash: str,
    current_scoped: ScopedSchemaRef,
    replace_temporal_predicates: Sequence[FilterPredicate] = (),
    add_predicates: Sequence[FilterPredicate] = (),
    temporal_columns: frozenset[str] = frozenset(),
    new_plan_id: str | None = None,
    fail_on_stale: bool = False,
) -> PlanRevision:
    """Apply controlled filter/temporal edits while preserving non-temporal filters cleanly."""
    stale_policy = base_policy_hash != current_policy_hash
    stale_schema = base_plan.scope_hash != current_scoped.scope_hash
    requires_reauth = stale_policy or stale_schema

    if requires_reauth and fail_on_stale:
        raise AuthorizationError(
            "Politika veya şema kapsamı değiştiği için plan yeniden yetkilendirme gerektirir."
        )

    preserved: list[FilterPredicate] = []
    replaced: list[FilterPredicate] = []
    updated_nodes: list[RelNode] = []

    for node in base_plan.tree.nodes:
        if isinstance(node, FilterNode):
            kept: list[FilterPredicate] = []
            for pred in node.predicates:
                if replace_temporal_predicates and _is_temporal_predicate(pred, temporal_columns):
                    replaced.append(pred)
                else:
                    kept.append(pred)
                    preserved.append(pred)
            new_preds = (*kept, *replace_temporal_predicates, *add_predicates)
            if not new_preds:
                new_preds = node.predicates
            updated_nodes.append(node.model_copy(update={"predicates": new_preds}))
        else:
            updated_nodes.append(node)

    updated_tree = base_plan.tree.model_copy(update={"nodes": tuple(updated_nodes)})
    revised_plan = compile_typed_logical_plan(
        plan_id=new_plan_id or f"{base_plan.plan_id}-rev",
        tree=updated_tree,
        scoped=current_scoped,
    )

    reasons: list[str] = []
    if stale_policy:
        reasons.append("policy_hash değişti")
    if stale_schema:
        reasons.append("scope_hash değişti")
    if replace_temporal_predicates:
        reasons.append(f"{len(replace_temporal_predicates)} zaman filtresi güncellendi")
    reasons.append(f"{len(preserved)} mevcut filtre korundu")

    return PlanRevision(
        base_plan_id=base_plan.plan_id,
        revised_plan=revised_plan,
        base_policy_hash=base_policy_hash,
        current_policy_hash=current_policy_hash,
        base_scope_hash=base_plan.scope_hash,
        current_scope_hash=current_scoped.scope_hash,
        preserved_filters=tuple(preserved),
        replaced_filters=tuple(replaced),
        requires_reauthorization=requires_reauth,
        requires_l6_revalidation=True,
        diff_summary="; ".join(reasons),
    )


def ensure_revision_fresh(revision: PlanRevision) -> None:
    """Raise ``AuthorizationError`` if the revision requires fresh authorization."""
    if revision.requires_reauthorization:
        raise AuthorizationError(
            "Politika veya şema sürümü eskidi; yürütmeden önce yeniden yetkilendirme gereklidir."
        )


__all__ = [
    "PlanRevision",
    "ensure_revision_fresh",
    "revise_logical_plan",
]
