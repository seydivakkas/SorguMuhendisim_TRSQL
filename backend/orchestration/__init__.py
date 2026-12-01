"""Orchestration: runs the request lifecycle L1 → L9.

The only module that composes other modules. It depends on the stage
Protocols in ``backend.core.ports``; concrete modules are wired in
:func:`build_default_pipeline` and :func:`build_hybrid_pipeline`.
See ``docs/architecture/request-lifecycle.md``.
"""

from __future__ import annotations

from backend.orchestration.abstention import (
    AbstentionAction,
    AnswerDecision,
    SelectiveMetrics,
    SelectivePredictionRecord,
    compute_selective_metrics,
    decide_answer_or_abstain,
)
from backend.orchestration.approval import (
    ApprovalToken,
    ExecutionApprovalStore,
    execute_approved_plan,
)
from backend.orchestration.bootstrap import (
    build_connection_pipelines_from_env,
    build_database_adapter_from_env,
    build_embedder_from_env,
    build_pipeline_from_env,
    parse_connections_env,
)
from backend.orchestration.candidate_ranker import (
    CandidateScore,
    RankedCandidateBundle,
    rerank_validated_candidates,
)
from backend.orchestration.clarification import (
    ClarificationManager,
    ClarificationOption,
    ClarificationSlotKind,
    ClarificationState,
)
from backend.orchestration.confidence import (
    CalibratedConfidence,
    LogisticCalibratorParams,
    calibrate_runtime_confidence,
)
from backend.orchestration.connection_dispatch import (
    ConnectionDispatcher,
    DispatchedConnection,
    ExecutionContext,
)
from backend.orchestration.connections import (
    AdapterFactory,
    ConnectionConflictError,
    ConnectionRegistry,
)
from backend.orchestration.conversation import (
    ConversationConflictError,
    ConversationState,
    ConversationStateStore,
    SessionIsolationEvidence,
)
from backend.orchestration.deadline import CancellationToken, DeadlineController, ExecutionPhase
from backend.orchestration.domain_router import (
    DomainAwareRouter,
    RoutingEvidence,
    RoutingFeatures,
    RoutingTarget,
)
from backend.orchestration.factory import build_default_pipeline, build_hybrid_pipeline
from backend.orchestration.inference_queue import (
    BoundedInferenceQueue,
    InferenceJob,
    JobStatus,
    QueueFullError,
)
from backend.orchestration.knowledge import KnowledgeAssembler
from backend.orchestration.pipeline import Pipeline, PipelineStages, PlanPreview, PreparedPlan
from backend.orchestration.profile_selection import (
    ProfileChoiceRequest,
    ProfileDecision,
    SlaTier,
    select_runtime_profile,
)
from backend.orchestration.retry_budget import RetryBudget, RetryOutcome, RetryTracker
from backend.orchestration.routing import ComplexityRouter
from backend.orchestration.schema_cache import (
    CachedPlanArtifact,
    CacheKey,
    TenantSchemaCache,
)
from backend.orchestration.secret_refs import (
    SecretReference,
    mask_secret_in_text,
    resolve_secret_ref,
)
from backend.orchestration.voting import (
    VotingOutcome,
    normalize_execution_result,
    select_consistent_candidate,
    vote_candidates,
)

__all__ = [
    "AbstentionAction",
    "AdapterFactory",
    "AnswerDecision",
    "ApprovalToken",
    "BoundedInferenceQueue",
    "CacheKey",
    "CachedPlanArtifact",
    "CalibratedConfidence",
    "CancellationToken",
    "CandidateScore",
    "ClarificationManager",
    "ClarificationOption",
    "ClarificationSlotKind",
    "ClarificationState",
    "ComplexityRouter",
    "ConnectionConflictError",
    "ConnectionDispatcher",
    "ConnectionRegistry",
    "ConversationConflictError",
    "ConversationState",
    "ConversationStateStore",
    "DeadlineController",
    "DispatchedConnection",
    "DomainAwareRouter",
    "ExecutionApprovalStore",
    "ExecutionContext",
    "ExecutionPhase",
    "InferenceJob",
    "JobStatus",
    "KnowledgeAssembler",
    "LogisticCalibratorParams",
    "Pipeline",
    "PipelineStages",
    "PlanPreview",
    "PreparedPlan",
    "ProfileChoiceRequest",
    "ProfileDecision",
    "QueueFullError",
    "RankedCandidateBundle",
    "RetryBudget",
    "RetryOutcome",
    "RetryTracker",
    "RoutingEvidence",
    "RoutingFeatures",
    "RoutingTarget",
    "SecretReference",
    "SelectiveMetrics",
    "SelectivePredictionRecord",
    "SessionIsolationEvidence",
    "SlaTier",
    "TenantSchemaCache",
    "VotingOutcome",
    "build_connection_pipelines_from_env",
    "build_database_adapter_from_env",
    "build_default_pipeline",
    "build_embedder_from_env",
    "build_hybrid_pipeline",
    "build_pipeline_from_env",
    "calibrate_runtime_confidence",
    "compute_selective_metrics",
    "decide_answer_or_abstain",
    "execute_approved_plan",
    "mask_secret_in_text",
    "normalize_execution_result",
    "parse_connections_env",
    "rerank_validated_candidates",
    "resolve_secret_ref",
    "select_consistent_candidate",
    "select_runtime_profile",
    "vote_candidates",
]
