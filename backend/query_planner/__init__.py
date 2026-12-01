"""L5 — Query Planner: turns the parsed question, linked schema and
knowledge into a model-independent :class:`QueryPlan`."""

from backend.query_planner.aggregation import AggregateSpec, RatioSpec, plan_aggregations
from backend.query_planner.drill import (
    DrillDirection,
    DrillHierarchyEdge,
    DrillRequest,
    plan_dimension_drill,
)
from backend.query_planner.grouping import (
    GroupingSpec,
    HavingOp,
    HavingPredicate,
    plan_grouping_and_having,
)
from backend.query_planner.intent import IntentSpec, extract_intent_spec
from backend.query_planner.joins import JoinSpec, PlannedJoin, plan_joins
from backend.query_planner.logical_plan import (
    LogicalPlanTypeError,
    LogicalPlanV2,
    NodeTypeSummary,
    SqlBaseType,
    TypedFieldSpec,
    compile_typed_logical_plan,
    to_v1_query_plan,
)
from backend.query_planner.multi_step import (
    AnalyticPlanDAG,
    AnalyticStepSpec,
    MultiStepBudgetError,
    MultiStepCycleError,
    build_analytic_plan_dag,
)
from backend.query_planner.planner import RuleBasedPlanner
from backend.query_planner.predicates import (
    BoundParameter,
    PredicateOp,
    PredicateSpec,
    plan_predicates,
)
from backend.query_planner.projection import (
    ProjectionColumn,
    ProjectionSpec,
    plan_projections,
)
from backend.query_planner.revision import (
    PlanRevision,
    ensure_revision_fresh,
    revise_logical_plan,
)
from backend.query_planner.setops import SetOpKind, SetOpSpec, plan_set_operation
from backend.query_planner.subqueries import (
    CtePlanSpec,
    SubqueryPredicateSpec,
    SubquerySpec,
    plan_subqueries_and_ctes,
)
from backend.query_planner.windows import (
    WindowFrameSpec,
    WindowFuncKind,
    WindowSpec,
    plan_window_function,
)

__all__ = [
    "AggregateSpec",
    "AnalyticPlanDAG",
    "AnalyticStepSpec",
    "BoundParameter",
    "CtePlanSpec",
    "DrillDirection",
    "DrillHierarchyEdge",
    "DrillRequest",
    "GroupingSpec",
    "HavingOp",
    "HavingPredicate",
    "IntentSpec",
    "JoinSpec",
    "LogicalPlanTypeError",
    "LogicalPlanV2",
    "MultiStepBudgetError",
    "MultiStepCycleError",
    "NodeTypeSummary",
    "PlanRevision",
    "PlannedJoin",
    "PredicateOp",
    "PredicateSpec",
    "ProjectionColumn",
    "ProjectionSpec",
    "RatioSpec",
    "RuleBasedPlanner",
    "SetOpKind",
    "SetOpSpec",
    "SqlBaseType",
    "SubqueryPredicateSpec",
    "SubquerySpec",
    "TypedFieldSpec",
    "WindowFrameSpec",
    "WindowFuncKind",
    "WindowSpec",
    "build_analytic_plan_dag",
    "compile_typed_logical_plan",
    "ensure_revision_fresh",
    "extract_intent_spec",
    "plan_aggregations",
    "plan_dimension_drill",
    "plan_grouping_and_having",
    "plan_joins",
    "plan_predicates",
    "plan_projections",
    "plan_set_operation",
    "plan_subqueries_and_ctes",
    "plan_window_function",
    "revise_logical_plan",
    "to_v1_query_plan",
]
