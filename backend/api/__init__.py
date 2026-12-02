"""L1 — HTTP API (FastAPI) & offline MCP tool adapter.

The only module allowed to import ``fastapi``. FastAPI is an optional
dependency (``pip install -e .[api]``) so the core pipeline can be tested
without a web server.
"""

from __future__ import annotations

from backend.api.app import (
    ComponentHealth,
    ComponentStatus,
    HealthSnapshot,
    QueryBody,
    ReadinessProbe,
    StartupCheck,
    create_app,
    create_default_app,
    evaluate_startup_check,
    parse_connection_owners_env,
)
from backend.api.connections import (
    ConnectionAdminService,
    ConnectionCreateBody,
    ConnectionSummary,
    ConnectionUpdateBody,
    create_connections_router,
)
from backend.api.feedback import (
    FeedbackCreateBody,
    FeedbackKind,
    FeedbackRecord,
    FeedbackReviewQueue,
    ReviewStatus,
    create_feedback_router,
)
from backend.api.governance import (
    ApprovalRecord,
    ApprovalStatus,
    ApprovalWorkflowService,
    ArtifactKind,
    DraftCreateBody,
    GovernanceConflictError,
    TransitionBody,
    create_governance_router,
)
from backend.api.mcp_server import TRSQLMCPServer
from backend.api.rate_limit import (
    ConcurrencyLimitExceededError,
    QuotaLease,
    RateLimiter,
    RateLimitExceededError,
    RequestTooLargeError,
    TokenBucketQuotaLimiter,
    check_connection_ownership,
    validate_request_size,
)
from backend.api.studio_v2 import create_studio_v2_router

__all__ = [
    "ApprovalRecord",
    "ApprovalStatus",
    "ApprovalWorkflowService",
    "ArtifactKind",
    "ComponentHealth",
    "ComponentStatus",
    "ConcurrencyLimitExceededError",
    "ConnectionAdminService",
    "ConnectionCreateBody",
    "ConnectionSummary",
    "ConnectionUpdateBody",
    "DraftCreateBody",
    "FeedbackCreateBody",
    "FeedbackKind",
    "FeedbackRecord",
    "FeedbackReviewQueue",
    "GovernanceConflictError",
    "HealthSnapshot",
    "QueryBody",
    "QuotaLease",
    "RateLimitExceededError",
    "RateLimiter",
    "ReadinessProbe",
    "RequestTooLargeError",
    "ReviewStatus",
    "StartupCheck",
    "TRSQLMCPServer",
    "TokenBucketQuotaLimiter",
    "TransitionBody",
    "check_connection_ownership",
    "create_app",
    "create_connections_router",
    "create_default_app",
    "create_feedback_router",
    "create_governance_router",
    "create_studio_v2_router",
    "evaluate_startup_check",
    "parse_connection_owners_env",
    "validate_request_size",
]
