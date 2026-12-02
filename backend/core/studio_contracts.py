"""Immutable Studio V2 DTO contracts shared across core, orchestration, and API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from backend.core.contracts import Contract, Dialect, JoinStep, PipelineOutcome

GovernanceStatus = Literal["draft", "review", "approved", "retired"]
PlanStatusV2 = Literal[
    "preview_ready",
    "needs_clarification",
    "rejected",
    "approved",
    "consumed",
    "stale",
]
BenchmarkSplitRole = Literal["dev", "calibration", "holdout"]
BenchmarkRunMode = Literal["synthetic_dry_run", "real_gpu_eval"]
BenchmarkJobStatus = Literal["queued", "running", "completed", "cancelled", "failed"]


# --------------------------------------------------------------------------- #
# Auth & Identity
# --------------------------------------------------------------------------- #


class AuthMeResponse(Contract):
    """Server-verified identity, roles, and UI capabilities (``GET /v2/auth/me``)."""

    actor_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    roles: tuple[str, ...]
    capabilities: tuple[str, ...]
    policy_revision: str = Field(min_length=1)
    session_expires_at: datetime | None = None


# --------------------------------------------------------------------------- #
# HITL Plans & SQL Explain/Validate
# --------------------------------------------------------------------------- #


class PlanPreviewDetailV2(Contract):
    """Sanitized semantic preview attached to a server-stored HITL plan."""

    tables: tuple[str, ...] = ()
    columns: tuple[str, ...] = ()
    metrics: tuple[str, ...] = ()
    explanation: str = ""
    rules: tuple[str, ...] = ()
    join_path: tuple[JoinStep, ...] = ()


class PlanResponseV2(Contract):
    """Server-owned plan preview response bound to version, scope, and policy hashes."""

    plan_id: str = Field(min_length=1)
    request_id: UUID
    version: int = Field(ge=1)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    sql_preview: str = ""
    preview: PlanPreviewDetailV2
    status: PlanStatusV2
    clarification_questions: tuple[str, ...] = ()
    error_message: str | None = None
    session_id: str | None = None
    session_revision: int | None = None


class PlanApproveResponseV2(Contract):
    """Opaque single-use approval token response for a server-stored plan."""

    approval_token: str = Field(min_length=1)
    plan_id: str = Field(min_length=1)
    sql_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: datetime
    status: Literal["approved"] = "approved"


class SqlExplainResponseV2(Contract):
    """Non-executing EXPLAIN plan output validated through L6 and policy."""

    connection_id: str = Field(min_length=1)
    dialect: Dialect
    explain_plan_text: str
    is_read_only: bool = True
    checked_at: datetime


class SessionTurnResponseV2(Contract):
    """Multi-turn session step returning an updated HITL plan without executing SQL."""

    session_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    status: str = Field(min_length=1)
    plan: PlanResponseV2 | None = None
    outcome: PipelineOutcome | None = None


# --------------------------------------------------------------------------- #
# Connections & Scoped Schema / Graph
# --------------------------------------------------------------------------- #


class ConnectionListItemDTO(Contract):
    """Sanitized connection descriptor without secret references or raw DSNs."""

    connection_id: str = Field(min_length=1)
    dialect: Dialect
    allowed_schemas: tuple[str, ...]
    revision: int = Field(ge=1)
    enabled: bool
    ready: bool | None = None


class ConnectionViewDTO(Contract):
    """Authorized connections inventory and active selection for the caller."""

    active_connection_id: str | None = None
    connections: tuple[ConnectionListItemDTO, ...]
    can_manage_connections: bool


class SelectConnectionResponseDTO(Contract):
    """Confirmed active connection switch response."""

    active_connection_id: str = Field(min_length=1)
    connection: ConnectionListItemDTO
    server_scope_revision: str = Field(min_length=1)


class SchemaGraphColumnDTO(Contract):
    name: str = Field(min_length=1)
    data_type: str
    is_primary_key: bool


class SchemaGraphNodeDTO(Contract):
    qualified_name: str = Field(min_length=1)
    table_name: str = Field(min_length=1)
    schema_name: str | None = None
    columns: tuple[SchemaGraphColumnDTO, ...]


class SchemaGraphEdgeDTO(Contract):
    constraint_name: str = Field(min_length=1)
    from_table: str = Field(min_length=1)
    from_columns: tuple[str, ...]
    to_table: str = Field(min_length=1)
    to_columns: tuple[str, ...]
    cardinality: Literal["1:1", "N:1", "1:N", "unknown"]


class SchemaGraphViewDTO(Contract):
    """RBAC-scoped ER graph; forbidden tables/columns are completely omitted."""

    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    nodes: tuple[SchemaGraphNodeDTO, ...]
    edges: tuple[SchemaGraphEdgeDTO, ...]


class SchemaExplorerEntryDTO(Contract):
    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    data_type: str
    nullable: bool
    is_primary_key: bool
    canonical_terms: tuple[str, ...] = ()
    description: str = ""


class SchemaViewDTO(Contract):
    """RBAC-scoped data dictionary entries for schema exploration."""

    connection_id: str = Field(min_length=1)
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    snapshot_revision: str = Field(min_length=1)
    entries: tuple[SchemaExplorerEntryDTO, ...]
    total_entries: int = Field(ge=0)


# --------------------------------------------------------------------------- #
# Knowledge & Metrics Catalog
# --------------------------------------------------------------------------- #


class KnowledgeDocItemDTO(Contract):
    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    source: str = Field(min_length=1)
    status: GovernanceStatus
    version: int = Field(ge=1)
    revision: int = Field(ge=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    author_id: str = Field(min_length=1)
    summary: str
    contains_raw_pii: Literal[False] = False


class KnowledgeViewDTO(Contract):
    current_user_id: str = Field(min_length=1)
    can_approve: bool
    documents: tuple[KnowledgeDocItemDTO, ...]


class MetricItemDTO(Contract):
    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    version: int = Field(ge=1)
    status: GovernanceStatus
    formula_text: str = Field(min_length=1)
    previous_version_formula: str | None = None
    grain: tuple[str, ...]
    lineage_sources: tuple[str, ...]
    active: bool = False


class MetricViewDTO(Contract):
    can_activate_metric: bool
    metrics: tuple[MetricItemDTO, ...]


# --------------------------------------------------------------------------- #
# Runtime & Security Policy
# --------------------------------------------------------------------------- #


class RuntimeProfileOptionDTO(Contract):
    profile_id: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    estimated_vram_mib: int = Field(gt=0)
    license_compliant: bool


class RuntimeLeaseInfoDTO(Contract):
    lease_id: str = Field(min_length=1)
    holder_tenant_id: str = Field(min_length=1)
    active_model_id: str = Field(min_length=1)


class RuntimeViewDTO(Contract):
    active_profile_id: str | None = None
    available_profiles: tuple[RuntimeProfileOptionDTO, ...]
    vram_budget_mib: int = Field(gt=0, le=8192)
    process_vram_mib: int | None = None
    device_vram_mib: int | None = None
    queue_depth: int | None = None
    active_lease: RuntimeLeaseInfoDTO | None = None
    can_swap_model: bool


class RoleScopeSummaryDTO(Contract):
    role_name: str = Field(min_length=1)
    allowed_tables: tuple[str, ...]
    denied_columns: tuple[str, ...]
    max_rows: int = Field(gt=0)


class PairedScenarioPreviewDTO(Contract):
    case_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    authorized_verdict: Literal["approved", "rejected"]
    unauthorized_verdict: Literal["approved", "rejected"]


class PolicyViewDTO(Contract):
    is_admin: bool
    policy_revision: int = Field(ge=1)
    server_authoritative_notice: str = Field(min_length=1)
    roles: tuple[RoleScopeSummaryDTO, ...]
    paired_scenarios: tuple[PairedScenarioPreviewDTO, ...]


class PolicyUpdateResponseDTO(Contract):
    """Response carrying both full PolicyView fields and the updated role summary."""

    is_admin: bool
    policy_revision: int = Field(ge=1)
    server_authoritative_notice: str = Field(min_length=1)
    roles: tuple[RoleScopeSummaryDTO, ...]
    paired_scenarios: tuple[PairedScenarioPreviewDTO, ...]
    role_name: str = Field(min_length=1)
    allowed_tables: tuple[str, ...]
    denied_columns: tuple[str, ...]
    max_rows: int = Field(gt=0)


# --------------------------------------------------------------------------- #
# Benchmarks & Experiment Compare
# --------------------------------------------------------------------------- #


class BenchmarkDatasetOptionDTO(Contract):
    dataset_id: str = Field(min_length=1)
    split_role: BenchmarkSplitRole
    sample_count: int = Field(ge=0)
    dataset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    split_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class BenchmarkRunRecordDTO(Contract):
    run_id: str = Field(min_length=1)
    mode: BenchmarkRunMode
    dataset_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    status: BenchmarkJobStatus
    ex_rate: float | None = None


class CancelBenchmarkResponseV2(Contract):
    run_id: str = Field(min_length=1)
    status: BenchmarkJobStatus
    cancelled: bool


class ExperimentViewDTO(Contract):
    split_manifest_ready: bool
    final_gpu_gate_approved: bool
    available_datasets: tuple[BenchmarkDatasetOptionDTO, ...]
    available_profiles: tuple[str, ...]
    previous_runs: tuple[BenchmarkRunRecordDTO, ...]


class ComparisonRunCardDTO(Contract):
    run_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    dataset_name: str = Field(min_length=1)
    sample_size: int = Field(ge=1)
    split_scope: Literal["pilot", "full"]
    ex_rate: float | None = None
    ex_denominator: int = Field(ge=1)
    ci_low: float | None = None
    ci_high: float | None = None
    p95_latency_ms: float | None = None
    git_sha: str = Field(min_length=1)
    split_hash: str | None = None
    sample_id_hash: str | None = None
    metric_version: str | None = None
    evaluator_version: str | None = None
    is_dirty: bool | None = None
    paired: bool | None = None


class ComparisonViewDTO(Contract):
    baseline: ComparisonRunCardDTO
    candidate: ComparisonRunCardDTO
    comparable: bool
    mismatch_reason: str | None = None
    ex_delta: float | None = None
    paired_delta_ex: float | None = None
    mcnemar_p_value: float | None = None


# --------------------------------------------------------------------------- #
# Audit, Dashboard, Exports, History & Release Settings
# --------------------------------------------------------------------------- #


class AuditTimelineEventDTO(Contract):
    event_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    stage: str = Field(min_length=1)
    status: str = Field(min_length=1)
    timestamp: datetime
    sanitized_detail: str
    contains_raw_prompt: Literal[False] = False


class AuditViewDTO(Contract):
    current_tenant_id: str = Field(min_length=1)
    can_view_global_metrics: bool
    global_requests_total: int | None = None
    global_security_violations_total: int | None = None
    events: tuple[AuditTimelineEventDTO, ...]
    next_cursor: str | None = None


class DashboardKpiItemDTO(Contract):
    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    version: int = Field(ge=1)
    formatted_value: str
    unit: str
    target_reference: str | None = None


class DashboardWidgetCardDTO(Contract):
    widget_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    chart_kind: Literal["bar", "line", "pie", "table"]
    labels: tuple[str, ...]
    values: tuple[float, ...]
    truncated: bool
    grand_total_label: str | None = None
    partial_total_label: str | None = None
    drillable_level: str | None = None


class DashboardViewDTO(Contract):
    dashboard_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    version: int = Field(ge=1)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    kpis: tuple[DashboardKpiItemDTO, ...]
    widgets: tuple[DashboardWidgetCardDTO, ...]
    can_export: bool


class DashboardDrilldownResponseDTO(Contract):
    plan_id: str = Field(min_length=1)
    request_id: UUID
    version: int = Field(ge=1)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    sql_preview: str = ""
    preview: PlanPreviewDetailV2
    status: PlanStatusV2 = "preview_ready"
    clarification_questions: tuple[str, ...] = ()
    error_message: str | None = None
    dimension_table: str = Field(min_length=1)
    target_column: str = Field(min_length=1)
    direction: Literal["drill_down", "roll_up"]


class ExportResponseDTO(Contract):
    export_id: str = Field(min_length=1)
    format: Literal["csv", "xlsx", "pdf"]
    filename: str = Field(min_length=1)
    content_type: str = Field(min_length=1)
    row_count: int = Field(ge=0)
    sanitized_formula_cells: int = Field(ge=0)
    truncated: bool
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: datetime
    download_url: str | None = None
    inline_content: str | None = None


class HistoryClearResponseDTO(Contract):
    cleared_count: int = Field(ge=0)
    cleared_at: datetime


class ReleaseActionResponseDTO(Contract):
    release_id: str = Field(min_length=1)
    status: str = Field(min_length=1)
    active_tag: str = Field(min_length=1)
    updated_at: datetime


class ScopedHistoryItemDTO(Contract):
    request_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    question: str
    connection_id: str = Field(min_length=1)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    executed_at: datetime
    expires_at: datetime
    is_expired: bool = False


class HistoryViewDTO(Contract):
    current_tenant_id: str = Field(min_length=1)
    current_user_id: str = Field(min_length=1)
    session_active: bool
    role_revoked: bool
    items: tuple[ScopedHistoryItemDTO, ...]


class OfflineAssetManifestDTO(Contract):
    wheels_present: bool
    models_verified: bool
    offline_env_enforced: bool = True
    external_network_calls: int = Field(default=0, ge=0)
    security_gate_passed: bool
    scenarios_passed: int = Field(ge=0)
    scenarios_total: int = Field(ge=0)
    rollback_tag: str = ""


class SettingsViewDTO(Contract):
    release_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    offline_mode_enforced: bool
    wheels_verified: bool
    models_verified: bool
    external_network_calls: int = Field(ge=0)
    security_gate_passed: bool
    scenarios_passed: int = Field(ge=0)
    scenarios_total: int = Field(ge=0)
    rollback_tag: str
    high_contrast_enabled: bool
    approved_for_release: bool
    blocking_reasons: tuple[str, ...] = ()


__all__ = [
    "AuditTimelineEventDTO",
    "AuditViewDTO",
    "AuthMeResponse",
    "BenchmarkDatasetOptionDTO",
    "BenchmarkJobStatus",
    "BenchmarkRunMode",
    "BenchmarkRunRecordDTO",
    "BenchmarkSplitRole",
    "CancelBenchmarkResponseV2",
    "ComparisonRunCardDTO",
    "ComparisonViewDTO",
    "ConnectionListItemDTO",
    "ConnectionViewDTO",
    "DashboardDrilldownResponseDTO",
    "DashboardKpiItemDTO",
    "DashboardViewDTO",
    "DashboardWidgetCardDTO",
    "ExperimentViewDTO",
    "ExportResponseDTO",
    "GovernanceStatus",
    "HistoryClearResponseDTO",
    "HistoryViewDTO",
    "KnowledgeDocItemDTO",
    "KnowledgeViewDTO",
    "MetricItemDTO",
    "MetricViewDTO",
    "OfflineAssetManifestDTO",
    "PairedScenarioPreviewDTO",
    "PlanApproveResponseV2",
    "PlanPreviewDetailV2",
    "PlanResponseV2",
    "PlanStatusV2",
    "PolicyUpdateResponseDTO",
    "PolicyViewDTO",
    "ReleaseActionResponseDTO",
    "RoleScopeSummaryDTO",
    "RuntimeLeaseInfoDTO",
    "RuntimeProfileOptionDTO",
    "RuntimeViewDTO",
    "SchemaExplorerEntryDTO",
    "SchemaGraphColumnDTO",
    "SchemaGraphEdgeDTO",
    "SchemaGraphNodeDTO",
    "SchemaGraphViewDTO",
    "SchemaViewDTO",
    "ScopedHistoryItemDTO",
    "SelectConnectionResponseDTO",
    "SessionTurnResponseV2",
    "SettingsViewDTO",
    "SqlExplainResponseV2",
]
