"""L6 — Multi-stage SQL verification.

Every candidate goes through syntax, AST, schema, authorization, injection,
cost, semantic and business-rule checks. Each failed check carries a
severity:

- ``REPAIRABLE`` → the orchestrator may regenerate with feedback
  (bounded by the retry budget, ADR-0006).
- ``SECURITY``  → hard reject, never retried (ADR-0005).

SQLGlot is used for parsing and AST analysis. It is *not* a security
guarantee on its own: the database layer still enforces read-only roles,
timeouts and row limits (defense in depth, see docs/security).
"""

from backend.sql_validator.aggregation import AggregateEvidence, validate_aggregation_semantics
from backend.sql_validator.business_rules import BusinessRuleSpec, validate_business_rules
from backend.sql_validator.cardinality import JoinRisk, validate_join_cardinality
from backend.sql_validator.cost import CostThresholds, check_ast_cost, evaluate_explain_plan
from backend.sql_validator.equivalence import (
    EquivalenceStatus,
    EquivalenceVerdict,
    check_sql_equivalence,
)
from backend.sql_validator.fanout import FanoutEvidence, detect_fanout_and_double_count
from backend.sql_validator.input_guard import screen_question_security
from backend.sql_validator.nulls import NullSemanticsEvidence, validate_null_semantics
from backend.sql_validator.predicates import PredicateEvidence, verify_predicate_consistency
from backend.sql_validator.projection import SemanticCheckEvidence, verify_projection_correctness
from backend.sql_validator.semantic import (
    FunctionalDependencyEvidence,
    evaluate_group_by_fd,
    validate_semantics,
)
from backend.sql_validator.temporal import TemporalEvidence, validate_temporal_boundaries
from backend.sql_validator.validator import SQLValidator

__all__ = [
    "AggregateEvidence",
    "BusinessRuleSpec",
    "CostThresholds",
    "EquivalenceStatus",
    "EquivalenceVerdict",
    "FanoutEvidence",
    "FunctionalDependencyEvidence",
    "JoinRisk",
    "NullSemanticsEvidence",
    "PredicateEvidence",
    "SQLValidator",
    "SemanticCheckEvidence",
    "TemporalEvidence",
    "check_ast_cost",
    "check_sql_equivalence",
    "detect_fanout_and_double_count",
    "evaluate_explain_plan",
    "evaluate_group_by_fd",
    "screen_question_security",
    "validate_aggregation_semantics",
    "validate_business_rules",
    "validate_join_cardinality",
    "validate_null_semantics",
    "validate_semantics",
    "validate_temporal_boundaries",
    "verify_predicate_consistency",
    "verify_projection_correctness",
]
