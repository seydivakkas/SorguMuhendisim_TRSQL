"""Studio V2 domain API router (Features #1-#7: Auth, HITL Plans, Schema, SQL, Knowledge, Metrics, Ops)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from backend.auth import derive_capabilities
from backend.core import (
    AuditViewDTO,
    AuthContext,
    AuthMeResponse,
    AuthorizationError,
    BenchmarkRunMode,
    BenchmarkRunRecordDTO,
    CancelBenchmarkResponseV2,
    ComparisonViewDTO,
    ConfigError,
    ConnectionListItemDTO,
    ConnectionViewDTO,
    DashboardDrilldownResponseDTO,
    DashboardViewDTO,
    Dialect,
    ExperimentViewDTO,
    ExportResponseDTO,
    GovernanceStatus,
    HistoryClearResponseDTO,
    HistoryViewDTO,
    KnowledgeDocItemDTO,
    KnowledgeViewDTO,
    MetricItemDTO,
    MetricViewDTO,
    PipelineOutcome,
    PlanApproveResponseV2,
    PlanResponseV2,
    PolicyUpdateResponseDTO,
    PolicyViewDTO,
    ReleaseActionResponseDTO,
    RuntimeViewDTO,
    SchemaGraphViewDTO,
    SchemaViewDTO,
    SecurityViolation,
    SelectConnectionResponseDTO,
    SessionTurnResponseV2,
    SettingsViewDTO,
    SqlExplainResponseV2,
)
from backend.observability import MetricsCollector
from backend.orchestration import (
    AuditQueryService,
    BenchmarkGateError,
    BenchmarkLabService,
    ConversationConflictError,
    DashboardService,
    HitlPlanService,
    KnowledgeConflictError,
    KnowledgeGovernanceService,
    MetricCatalogConflictError,
    MetricsCatalogService,
    PlanConflictError,
    PolicyRevisionConflictError,
    ReleaseGateConflictError,
    ReleaseGateService,
    RuntimeControlService,
    RuntimeSwapConflictError,
    ScopedHistoryStore,
    SecurityPolicyService,
    StudioConnectionService,
    StudioSchemaService,
)

# --------------------------------------------------------------------------- #
# Request Payloads (strict extra="forbid")
# --------------------------------------------------------------------------- #


class CreatePlanV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    session_id: str | None = None


class ApprovePlanV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: StrictInt = Field(ge=1)
    expected_plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed_tables: tuple[str, ...] | None = None


class ExecutePlanV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_token: str = Field(min_length=1)


class SessionTurnV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    expected_revision: StrictInt = Field(ge=0)


class CreateConnectionV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=1)
    dialect: Dialect
    secret_ref: str = Field(min_length=1)
    allowed_schemas: tuple[str, ...] = ("public",)
    enabled: bool = True


class SqlExplainV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=8000)


class SqlValidateV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=8000)
    base_plan_id: str | None = None


class KnowledgeCreateV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=256)
    source: str = Field(default="kurumsal-sozluk", min_length=1, max_length=128)
    summary: str = Field(min_length=1, max_length=4000)


class KnowledgeTransitionV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1)
    expected_version: StrictInt | None = Field(default=None, ge=1)
    expected_revision: StrictInt | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _require_expected_version(self) -> KnowledgeTransitionV2Body:
        if self.expected_version is None and self.expected_revision is None:
            raise ValueError("expected_version veya expected_revision belirtilmelidir.")
        return self

    @property
    def target_version(self) -> int:
        val = self.expected_version if self.expected_version is not None else self.expected_revision
        if val is None:
            raise ValueError("expected_version veya expected_revision belirtilmelidir.")
        return int(val)


class MetricCreateV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=256)
    formula_text: str = Field(min_length=1, max_length=2000)
    grain: tuple[str, ...] = ()
    lineage_sources: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    status: GovernanceStatus = "draft"


class MetricActivateV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: StrictInt = Field(ge=1)


class RuntimeSwapV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_profile_id: str | None = Field(default=None, min_length=1)
    profile_id: str | None = Field(default=None, min_length=1)
    expected_lease_id: str | None = None

    @model_validator(mode="after")
    def _require_target_profile(self) -> RuntimeSwapV2Body:
        if not self.target_profile_id and not self.profile_id:
            raise ValueError("target_profile_id veya profile_id belirtilmelidir.")
        return self

    @property
    def resolved_profile_id(self) -> str:
        val = self.target_profile_id or self.profile_id
        if val is None:
            raise ValueError("target_profile_id veya profile_id belirtilmelidir.")
        return val


class UpdateRoleMaxRowsV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_rows: StrictInt = Field(gt=0, le=100_000)
    expected_revision: StrictInt | None = Field(default=None, ge=1)
    expected_policy_revision: str | None = None


class LaunchBenchmarkV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    mode: BenchmarkRunMode


class DashboardDrilldownV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dashboard_id: str = Field(min_length=1)
    widget_id: str = Field(min_length=1)
    level: str = Field(min_length=1)
    filter_value: str | None = None
    direction: str = "drill_down"


class CreateExportV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_ref: str = Field(min_length=1)
    format: str = Field(min_length=1)
    expected_policy_hash: str | None = None


class ReleaseApproveV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    release_id: str | None = None
    reason: str | None = None


class ReleaseRollbackV2Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rollback_tag: str | None = None
    reason: str | None = None


# --------------------------------------------------------------------------- #
# Router Factory
# --------------------------------------------------------------------------- #


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if authorization[:7].lower() == "bearer ":
        return authorization[7:].strip() or None
    return None


def _etag_matches(if_none_match: str | None, etag: str) -> bool:
    if not if_none_match:
        return False
    cleaned = [part.strip() for part in if_none_match.split(",")]
    return "*" in cleaned or etag in cleaned or etag.strip('"') in [p.strip('"') for p in cleaned]


def create_studio_v2_router(
    *,
    current_user_dep: Callable[..., AuthContext],
    enforce_payload_dep: Callable[[Request], object],
    check_rate_limit: Callable[[AuthContext], None],
    validate_text_size: Callable[[str], None],
    auth_provider: object,
    connections: StudioConnectionService,
    schema_service: StudioSchemaService,
    plan_service: HitlPlanService | None,
    knowledge_service: KnowledgeGovernanceService,
    metrics_catalog: MetricsCatalogService,
    runtime_service: RuntimeControlService,
    security_service: SecurityPolicyService,
    benchmark_service: BenchmarkLabService,
    audit_service: AuditQueryService,
    dashboard_service: DashboardService | None,
    history_store: ScopedHistoryStore,
    release_service: ReleaseGateService,
    metrics_collector: MetricsCollector | None = None,
    now: Callable[[], datetime] | None = None,
) -> APIRouter:
    """Create the consolidated Studio V2 router enforcing server-side auth, RBAC, and validation."""
    router = APIRouter(prefix="/v2", tags=["studio-v2"])

    def _now() -> datetime | None:
        return now() if now is not None else None

    def _require_plans() -> HitlPlanService:
        if plan_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sorgu planlama hattı hazır değil.",
            )
        return plan_service

    # ---- Auth & Identity ----

    @router.get("/auth/me", response_model=AuthMeResponse)
    def auth_me(
        auth: AuthContext = Depends(current_user_dep),
        authorization: str | None = Header(default=None),
    ) -> AuthMeResponse:
        token = _extract_bearer(authorization)
        expires_at: datetime | None = None
        exp_fn = getattr(auth_provider, "token_expires_at", None)
        if callable(exp_fn):
            maybe_exp = exp_fn(token)
            if isinstance(maybe_exp, datetime):
                expires_at = maybe_exp
        return AuthMeResponse(
            actor_id=auth.user_id,
            tenant_id=auth.tenant_id,
            roles=tuple(sorted(auth.roles)),
            capabilities=derive_capabilities(auth.roles),
            policy_revision=security_service.policy_revision_for(auth),
            session_expires_at=expires_at,
        )

    # ---- Exact-SQL HITL Plans & Sessions ----

    @router.post("/plans", response_model=PlanResponseV2, dependencies=[Depends(enforce_payload_dep)])
    def create_plan_v2(
        body: CreatePlanV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> PlanResponseV2:
        check_rate_limit(auth)
        validate_text_size(body.question)
        svc = _require_plans()
        try:
            return svc.create_plan(
                auth=auth,
                question=body.question,
                connection_id=body.connection_id,
                session_id=body.session_id,
                now=_now(),
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ConversationConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ConfigError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post(
        "/plans/{plan_id}/approve",
        response_model=PlanApproveResponseV2,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def approve_plan_v2(
        plan_id: str,
        body: ApprovePlanV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> PlanApproveResponseV2:
        check_rate_limit(auth)
        svc = _require_plans()
        try:
            return svc.approve_plan(
                auth=auth,
                plan_id=plan_id,
                expected_version=int(body.expected_version),
                expected_plan_hash=body.expected_plan_hash,
                expected_scope_hash=body.expected_scope_hash,
                now=_now(),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except PlanConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post(
        "/plans/{plan_id}/execute",
        response_model=PipelineOutcome,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def execute_plan_v2(
        plan_id: str,
        body: ExecutePlanV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> PipelineOutcome:
        check_rate_limit(auth)
        svc = _require_plans()
        try:
            return svc.execute_plan(
                auth=auth,
                plan_id=plan_id,
                approval_token=body.approval_token,
                now=_now(),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except PlanConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post(
        "/sessions/{session_id}/turns",
        response_model=SessionTurnResponseV2,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def session_turn_v2(
        session_id: str,
        body: SessionTurnV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> SessionTurnResponseV2:
        check_rate_limit(auth)
        validate_text_size(body.question)
        svc = _require_plans()
        try:
            return svc.run_session_turn(
                auth=auth,
                session_id=session_id,
                question=body.question,
                connection_id=body.connection_id,
                expected_revision=int(body.expected_revision),
                now=_now(),
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ConversationConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ---- Connections & Scoped Schema / Graph ----

    @router.get("/connections", response_model=ConnectionViewDTO)
    def list_connections_v2(auth: AuthContext = Depends(current_user_dep)) -> ConnectionViewDTO:
        return connections.list_connections(auth)

    @router.post(
        "/connections",
        response_model=ConnectionListItemDTO,
        status_code=201,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def create_connection_v2(
        body: CreateConnectionV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> ConnectionListItemDTO:
        try:
            return connections.create_connection(
                auth,
                connection_id=body.connection_id,
                dialect=body.dialect,
                secret_ref=body.secret_ref,
                allowed_schemas=body.allowed_schemas,
                enabled=body.enabled,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ConfigError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/connections/{connection_id}/select", response_model=SelectConnectionResponseDTO)
    def select_connection_v2(
        connection_id: str,
        auth: AuthContext = Depends(current_user_dep),
    ) -> SelectConnectionResponseDTO:
        try:
            return connections.select_connection(auth, connection_id)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @router.get("/connections/{connection_id}/schema", response_model=SchemaViewDTO)
    def get_schema_v2(
        connection_id: str,
        response: Response,
        q: str | None = Query(default=None),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=500, ge=1, le=2000),
        if_none_match: str | None = Header(default=None),
        auth: AuthContext = Depends(current_user_dep),
    ) -> SchemaViewDTO | Response:
        try:
            view, etag = schema_service.get_schema_view(auth, connection_id, q=q, offset=offset, limit=limit)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        response.headers["ETag"] = etag
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Authorization"
        if _etag_matches(if_none_match, etag):
            return Response(status_code=304, headers=dict(response.headers))
        return view

    @router.get("/connections/{connection_id}/schema/graph", response_model=SchemaGraphViewDTO)
    def get_schema_graph_v2(
        connection_id: str,
        response: Response,
        if_none_match: str | None = Header(default=None),
        auth: AuthContext = Depends(current_user_dep),
    ) -> SchemaGraphViewDTO | Response:
        try:
            view, etag = schema_service.get_schema_graph(auth, connection_id)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        response.headers["ETag"] = etag
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Authorization"
        if _etag_matches(if_none_match, etag):
            return Response(status_code=304, headers=dict(response.headers))
        return view

    # ---- SQL Explain & Validate ----

    @router.post(
        "/sql/explain",
        response_model=SqlExplainResponseV2,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def explain_sql_v2(
        body: SqlExplainV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> SqlExplainResponseV2:
        check_rate_limit(auth)
        caps = derive_capabilities(auth.roles)
        if "sql:explain" not in caps:
            raise HTTPException(status_code=403, detail="SQL EXPLAIN işlemi için yetkiniz yok.")
        svc = _require_plans()
        try:
            return svc.explain_sql(
                auth=auth,
                connection_id=body.connection_id,
                sql=body.sql,
                now=_now(),
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/sql/validate",
        response_model=PlanResponseV2,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def validate_sql_v2(
        body: SqlValidateV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> PlanResponseV2:
        check_rate_limit(auth)
        caps = derive_capabilities(auth.roles)
        if "sql:validate" not in caps:
            raise HTTPException(status_code=403, detail="SQL doğrulama işlemi için yetkiniz yok.")
        svc = _require_plans()
        try:
            return svc.validate_edited_sql(
                auth=auth,
                connection_id=body.connection_id,
                sql=body.sql,
                base_plan_id=body.base_plan_id,
                now=_now(),
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ---- Knowledge Governance ----

    @router.get("/knowledge", response_model=KnowledgeViewDTO)
    def list_knowledge_v2(
        status_filter: GovernanceStatus | None = Query(default=None, alias="status"),
        auth: AuthContext = Depends(current_user_dep),
    ) -> KnowledgeViewDTO:
        return knowledge_service.list_documents(auth, status_filter=status_filter)

    @router.post(
        "/knowledge",
        response_model=KnowledgeDocItemDTO,
        status_code=201,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def create_knowledge_v2(
        body: KnowledgeCreateV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> KnowledgeDocItemDTO:
        try:
            return knowledge_service.create_draft(
                auth,
                doc_id=body.doc_id,
                title=body.title,
                source=body.source,
                summary=body.summary,
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KnowledgeConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post(
        "/knowledge/{doc_id}/transition",
        response_model=KnowledgeDocItemDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def transition_knowledge_v2(
        doc_id: str,
        body: KnowledgeTransitionV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> KnowledgeDocItemDTO:
        try:
            return knowledge_service.transition(
                auth,
                doc_id=doc_id,
                action=body.action,
                expected_version=body.target_version,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KnowledgeConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ---- Metrics Catalog ----

    @router.get("/metrics-catalog", response_model=MetricViewDTO)
    def list_metrics_catalog_v2(auth: AuthContext = Depends(current_user_dep)) -> MetricViewDTO:
        return metrics_catalog.list_metrics(auth)

    @router.post(
        "/metrics-catalog",
        response_model=MetricItemDTO,
        status_code=201,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def create_metric_v2(
        body: MetricCreateV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> MetricItemDTO:
        try:
            return metrics_catalog.create_metric(
                auth,
                metric_id=body.metric_id,
                name=body.name,
                formula_text=body.formula_text,
                grain=body.grain,
                lineage_sources=body.lineage_sources,
                dependencies=body.dependencies,
                status=body.status,
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/metrics-catalog/{metric_id}/activate",
        response_model=MetricItemDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def activate_metric_v2(
        metric_id: str,
        body: MetricActivateV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> MetricItemDTO:
        try:
            return metrics_catalog.activate_metric(
                auth,
                metric_id=metric_id,
                expected_version=int(body.expected_version),
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except MetricCatalogConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ---- Runtime & GPU Lease ----

    @router.get("/runtime", response_model=RuntimeViewDTO)
    def get_runtime_v2(auth: AuthContext = Depends(current_user_dep)) -> RuntimeViewDTO:
        return runtime_service.get_runtime_view(auth)

    @router.post(
        "/runtime/swap",
        response_model=RuntimeViewDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def swap_runtime_v2(
        body: RuntimeSwapV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> RuntimeViewDTO:
        try:
            return runtime_service.swap_profile(
                auth,
                target_profile_id=body.resolved_profile_id,
                expected_lease_id=body.expected_lease_id,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except RuntimeSwapConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ---- Security Policies ----

    @router.get("/security/policies", response_model=PolicyViewDTO)
    def get_security_policies_v2(auth: AuthContext = Depends(current_user_dep)) -> PolicyViewDTO:
        return security_service.get_policy_view(auth)

    @router.put(
        "/security/roles/{role}/max-rows",
        response_model=PolicyUpdateResponseDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def update_role_max_rows_v2(
        role: str,
        body: UpdateRoleMaxRowsV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> PolicyUpdateResponseDTO:
        try:
            return security_service.update_role_max_rows(
                auth,
                role=role,
                max_rows=int(body.max_rows),
                expected_revision=int(body.expected_revision) if body.expected_revision is not None else None,
                expected_policy_revision=body.expected_policy_revision,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PolicyRevisionConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ---- Benchmarks & Experiment Compare ----

    @router.get("/benchmarks", response_model=ExperimentViewDTO)
    def list_benchmarks_v2(auth: AuthContext = Depends(current_user_dep)) -> ExperimentViewDTO:
        return benchmark_service.list_experiments(auth)

    @router.post(
        "/benchmarks",
        response_model=BenchmarkRunRecordDTO,
        status_code=201,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def launch_benchmark_v2(
        body: LaunchBenchmarkV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> BenchmarkRunRecordDTO:
        try:
            return benchmark_service.launch_benchmark(
                auth,
                dataset_id=body.dataset_id,
                profile_id=body.profile_id,
                mode=body.mode,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except BenchmarkGateError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/benchmarks/{run_id}/cancel", response_model=CancelBenchmarkResponseV2)
    def cancel_benchmark_v2(
        run_id: str,
        auth: AuthContext = Depends(current_user_dep),
    ) -> CancelBenchmarkResponseV2:
        try:
            return benchmark_service.cancel_benchmark(auth, run_id=run_id)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except BenchmarkGateError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/experiments/compare", response_model=ComparisonViewDTO)
    def compare_experiments_v2(
        baseline_id: str | None = Query(default=None),
        candidate_id: str | None = Query(default=None),
        auth: AuthContext = Depends(current_user_dep),
    ) -> ComparisonViewDTO:
        try:
            return benchmark_service.compare_runs(
                auth,
                baseline_id=baseline_id,
                candidate_id=candidate_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ---- Audit & Admin Metrics ----

    @router.get("/audit", response_model=AuditViewDTO)
    def get_audit_v2(
        tenant_id: str | None = Query(default=None),
        stage: str | None = Query(default=None),
        status_filter: str | None = Query(default=None, alias="status"),
        since: datetime | None = Query(default=None),
        until: datetime | None = Query(default=None),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
        auth: AuthContext = Depends(current_user_dep),
    ) -> AuditViewDTO:
        try:
            return audit_service.query_audit(
                auth,
                requested_tenant_id=tenant_id,
                stage=stage,
                status=status_filter,
                since=since,
                until=until,
                offset=offset,
                limit=limit,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @router.get("/metrics")
    def get_metrics_v2(auth: AuthContext = Depends(current_user_dep)) -> dict[str, object]:
        if "admin" not in {r.lower() for r in auth.roles}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Metrik uç noktası için yönetici (admin) yetkisi gereklidir.",
            )
        if metrics_collector is None:
            return {
                "enabled": False,
                "requests_total": None,
                "retries_total": None,
                "security_violations_total": None,
                "clarifications_total": None,
                "template_bypasses_total": None,
                "outcomes_by_status": {},
                "routing_modes": {},
                "otel_enabled": None,
            }
        snap = metrics_collector.snapshot()
        return {
            "enabled": True,
            "requests_total": snap.requests_total,
            "retries_total": snap.retries_total,
            "security_violations_total": snap.security_violations_total,
            "clarifications_total": snap.clarifications_total,
            "template_bypasses_total": snap.template_bypasses_total,
            "outcomes_by_status": snap.outcomes_by_status,
            "routing_modes": snap.routing_modes,
            "otel_enabled": snap.otel_enabled,
        }

    # ---- Dashboard, Drilldown & Exports ----

    @router.get("/dashboard", response_model=DashboardViewDTO)
    def get_dashboard_v2(
        dashboard_id: str | None = Query(default=None),
        auth: AuthContext = Depends(current_user_dep),
    ) -> DashboardViewDTO:
        if dashboard_service is None:
            raise HTTPException(status_code=503, detail="Pano servisi hazır değil.")
        try:
            return dashboard_service.get_dashboard(auth, dashboard_id=dashboard_id, now=_now())
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/dashboard/drilldown",
        response_model=DashboardDrilldownResponseDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def drilldown_dashboard_v2(
        body: DashboardDrilldownV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> DashboardDrilldownResponseDTO:
        if dashboard_service is None:
            raise HTTPException(status_code=503, detail="Pano servisi hazır değil.")
        check_rate_limit(auth)
        try:
            return dashboard_service.drilldown(
                auth,
                dashboard_id=body.dashboard_id,
                widget_id=body.widget_id,
                level=body.level,
                filter_value=body.filter_value,
                direction=body.direction,
                now=_now(),
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/exports",
        response_model=ExportResponseDTO,
        status_code=201,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def create_export_v2(
        body: CreateExportV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> ExportResponseDTO:
        if dashboard_service is None:
            raise HTTPException(status_code=503, detail="Dışa aktarma servisi hazır değil.")
        try:
            return dashboard_service.create_export(
                auth,
                report_ref=body.report_ref,
                export_format=body.format,
                expected_policy_hash=body.expected_policy_hash,
                now=_now(),
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ConfigError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ---- Scoped History ----

    @router.get("/history", response_model=HistoryViewDTO)
    def get_history_v2(auth: AuthContext = Depends(current_user_dep)) -> HistoryViewDTO:
        return history_store.list_history(auth, now=_now())

    @router.delete("/history", response_model=HistoryClearResponseDTO)
    def clear_history_v2(
        request_id: str | None = Query(default=None),
        auth: AuthContext = Depends(current_user_dep),
    ) -> HistoryClearResponseDTO:
        return history_store.clear_history(auth, request_id=request_id, now=_now())

    # ---- Release Settings ----

    @router.get("/settings/release", response_model=SettingsViewDTO)
    def get_release_settings_v2(auth: AuthContext = Depends(current_user_dep)) -> SettingsViewDTO:
        return release_service.get_settings(auth)

    @router.post(
        "/settings/release/approve",
        response_model=ReleaseActionResponseDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def approve_release_v2(
        body: ReleaseApproveV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> ReleaseActionResponseDTO:
        try:
            return release_service.approve_release(
                auth,
                release_id=body.release_id,
                reason=body.reason,
                now=_now(),
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ReleaseGateConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post(
        "/settings/release/rollback",
        response_model=ReleaseActionResponseDTO,
        dependencies=[Depends(enforce_payload_dep)],
    )
    def rollback_release_v2(
        body: ReleaseRollbackV2Body,
        auth: AuthContext = Depends(current_user_dep),
    ) -> ReleaseActionResponseDTO:
        try:
            return release_service.rollback_release(
                auth,
                rollback_tag=body.rollback_tag,
                reason=body.reason,
                now=_now(),
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ReleaseGateConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return router


__all__ = ["create_studio_v2_router"]
