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
    build_adapter_factory_from_env,
    build_database_adapter_from_env,
    build_embedder_from_env,
    build_pipeline_from_env,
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
from backend.orchestration.pipeline import Pipeline, PipelineStages, PlanPreview
from backend.orchestration.plan_store import (
    ExecutionObserver,
    HitlPlanService,
    PlanConflictError,
    PlanStore,
    StoredPlan,
)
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
from backend.orchestration.studio_audit import AuditQueryService
from backend.orchestration.studio_benchmarks import BenchmarkGateError, BenchmarkLabService
from backend.orchestration.studio_connections import (
    ActiveConnectionStore,
    StudioConnectionService,
    seed_registry_from_single_adapter,
)
from backend.orchestration.studio_dashboard import DashboardService
from backend.orchestration.studio_history import ScopedHistoryStore
from backend.orchestration.studio_knowledge import KnowledgeConflictError, KnowledgeGovernanceService
from backend.orchestration.studio_metrics import MetricCatalogConflictError, MetricsCatalogService
from backend.orchestration.studio_release import ReleaseGateConflictError, ReleaseGateService
from backend.orchestration.studio_runtime import RuntimeControlService, RuntimeSwapConflictError
from backend.orchestration.studio_schema import StudioSchemaService
from backend.orchestration.studio_security import PolicyRevisionConflictError, SecurityPolicyService
from backend.orchestration.voting import (
    VotingOutcome,
    normalize_execution_result,
    select_consistent_candidate,
    vote_candidates,
)

__all__ = [
    "AbstentionAction",
    "ActiveConnectionStore",
    "AdapterFactory",
    "AnswerDecision",
    "ApprovalToken",
    "AuditQueryService",
    "BenchmarkGateError",
    "BenchmarkLabService",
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
    "DashboardService",
    "DeadlineController",
    "DispatchedConnection",
    "DomainAwareRouter",
    "ExecutionApprovalStore",
    "ExecutionContext",
    "ExecutionObserver",
    "ExecutionPhase",
    "HitlPlanService",
    "InferenceJob",
    "JobStatus",
    "KnowledgeAssembler",
    "KnowledgeConflictError",
    "KnowledgeGovernanceService",
    "LogisticCalibratorParams",
    "MetricCatalogConflictError",
    "MetricsCatalogService",
    "Pipeline",
    "PipelineStages",
    "PlanConflictError",
    "PlanPreview",
    "PlanStore",
    "PolicyRevisionConflictError",
    "ProfileChoiceRequest",
    "ProfileDecision",
    "QueueFullError",
    "RankedCandidateBundle",
    "ReleaseGateConflictError",
    "ReleaseGateService",
    "RetryBudget",
    "RetryOutcome",
    "RetryTracker",
    "RoutingEvidence",
    "RoutingFeatures",
    "RoutingTarget",
    "RuntimeControlService",
    "RuntimeSwapConflictError",
    "ScopedHistoryStore",
    "SecretReference",
    "SecurityPolicyService",
    "SelectiveMetrics",
    "SelectivePredictionRecord",
    "SessionIsolationEvidence",
    "SlaTier",
    "StoredPlan",
    "StudioConnectionService",
    "StudioSchemaService",
    "TenantSchemaCache",
    "VotingOutcome",
    "build_adapter_factory_from_env",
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
    "rerank_validated_candidates",
    "resolve_secret_ref",
    "seed_registry_from_single_adapter",
    "select_consistent_candidate",
    "select_runtime_profile",
    "vote_candidates",
]
