"""Bounded multi-step analytical DAG planner with cycle/budget & minimization guards (V2/F7.06)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field

from backend.core import AuthorizationError, Contract
from backend.core.errors import ConfigError
from backend.query_planner.logical_plan import LogicalPlanV2


class MultiStepCycleError(ConfigError):
    """Raised when a multi-step analytical plan contains a dependency cycle or dangling ref."""


class MultiStepBudgetError(ConfigError):
    """Raised when a multi-step plan exceeds the bounded step budget."""


class AnalyticStepSpec(Contract):
    """Single authorized, data-minimized step within a multi-step analytic DAG."""

    step_id: str = Field(min_length=1)
    depends_on: tuple[str, ...] = ()
    plan: LogicalPlanV2
    minimized_columns: tuple[str, ...] = Field(min_length=1)
    approved: bool = True


class AnalyticPlanDAG(Contract):
    """Verified acyclic multi-step execution plan bounded by budget and per-step L6 approval."""

    dag_id: str = Field(min_length=1)
    steps: tuple[AnalyticStepSpec, ...] = Field(min_length=1)
    execution_order: tuple[str, ...]
    max_steps_budget: int = Field(ge=1)
    intermediate_minimized: Literal[True] = True
    requires_l6_per_step: Literal[True] = True


def build_analytic_plan_dag(
    dag_id: str,
    *,
    steps: Sequence[AnalyticStepSpec],
    max_steps_budget: int = 4,
) -> AnalyticPlanDAG:
    """Validate bounded acyclic multi-step plan with intermediate column minimization."""
    if not steps:
        raise ValueError("Çok adımlı analitik plan en az bir adım içermelidir.")
    if len(steps) > max_steps_budget:
        raise MultiStepBudgetError(
            f"Adım sayısı ({len(steps)}) izin verilen bütçe sınırını ({max_steps_budget}) aşıyor."
        )

    by_id: dict[str, AnalyticStepSpec] = {}
    for step in steps:
        if step.step_id in by_id:
            raise ValueError(f"Yinelenen analitik adım kimliği: {step.step_id}")
        if not step.approved:
            raise AuthorizationError(f"Onaysız analitik adım yürütülemez: {step.step_id}")
        plan_cols = {c.name.lower() for c in step.plan.output_columns}
        for col in step.minimized_columns:
            if col.strip().lower() not in plan_cols:
                raise ValueError(
                    f"Veri minimizasyonu sütunu adım çıktısında mevcut değil: {step.step_id}.{col}"
                )
        by_id[step.step_id] = step

    for step in steps:
        for dep in step.depends_on:
            if dep not in by_id:
                raise MultiStepCycleError(f"Eksik veya tanımsız adım bağımlılığı: {step.step_id} -> {dep}")

    visiting: set[str] = set()
    visited: set[str] = set()
    order: list[str] = []

    def dfs(sid: str) -> None:
        if sid in visiting:
            raise MultiStepCycleError(f"Çok adımlı analitik planda döngü tespit edildi: {sid}")
        if sid in visited:
            return
        visiting.add(sid)
        for dep in by_id[sid].depends_on:
            dfs(dep)
        visiting.remove(sid)
        visited.add(sid)
        order.append(sid)

    for step in steps:
        dfs(step.step_id)

    return AnalyticPlanDAG(
        dag_id=dag_id,
        steps=tuple(steps),
        execution_order=tuple(order),
        max_steps_budget=max_steps_budget,
        intermediate_minimized=True,
        requires_l6_per_step=True,
    )


__all__ = [
    "AnalyticPlanDAG",
    "AnalyticStepSpec",
    "MultiStepBudgetError",
    "MultiStepCycleError",
    "build_analytic_plan_dag",
]
