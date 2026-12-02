"""FastAPI application factory (L1 — API & Security Gateway)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Collection, Mapping
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from backend.api.connections import ConnectionAdminService, create_connections_router
from backend.api.feedback import FeedbackReviewQueue, create_feedback_router
from backend.api.governance import ApprovalWorkflowService, create_governance_router
from backend.api.rate_limit import (
    RateLimiter,
    RequestTooLargeError,
    check_connection_ownership,
    validate_request_size,
)
from backend.api.studio_v2 import create_studio_v2_router
from backend.auth import OIDCAuthProvider, OIDCConfig, RolePolicy, load_auth_provider, load_role_policies
from backend.core.config import (
    AuthSettings,
    DeploymentMode,
    Settings,
    load_settings,
    resolve_deployment_mode,
    validate_runtime_config,
)
from backend.core.contracts import (
    AuthContext,
    Contract,
    Dialect,
    PipelineOutcome,
    QueryRequest,
)
from backend.core.errors import AuthorizationError, ConfigError, SecurityViolation
from backend.observability import InMemoryAuditSink, MetricsCollector
from backend.model_engine.fixed_core import FIXED_MODEL_ID
from backend.orchestration import (
    AuditQueryService,
    BenchmarkLabService,
    ConnectionRegistry,
    DashboardService,
    ExecutionApprovalStore,
    HitlPlanService,
    KnowledgeGovernanceService,
    MetricsCatalogService,
    Pipeline,
    PlanConflictError,
    PlanPreview,
    PlanStore,
    ReleaseGateService,
    RuntimeControlService,
    ScopedHistoryStore,
    SecurityPolicyService,
    StudioConnectionService,
    StudioSchemaService,
    TenantSchemaCache,
    build_adapter_factory_from_env,
    build_pipeline_from_env,
    seed_registry_from_single_adapter,
)


class AuthProvider(Protocol):
    def authenticate(self, token: str | None) -> AuthContext: ...


_AUTH_FAILURES_PER_MINUTE = 10


class QueryBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    session_id: str | None = None


class PlanCommitBody(BaseModel):
    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    dialect: Dialect = Dialect.POSTGRES
    sql: str = Field(min_length=1, max_length=8000)


class ApprovedQueryBody(BaseModel):
    token_id: str = Field(min_length=1)
    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_sql: str | None = None
    session_id: str | None = None


class StartupCheck(Contract):
    """Fail-closed readiness checklist for API startup (V2/F0.05)."""

    deployment_mode: DeploymentMode
    ownership_configured: bool
    policies_configured: bool
    auth_configured: bool
    db_role_configured: bool
    connection_registry_configured: bool
    ready: bool
    missing_checks: tuple[str, ...] = ()


class ComponentStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


class ComponentHealth(Contract):
    """Sanitized status of a single runtime dependency (V2/F0.06)."""

    name: str = Field(min_length=1)
    status: ComponentStatus
    message: str = ""


class HealthSnapshot(Contract):
    """Aggregated readiness snapshot; detailed view requires authorized access."""

    status: ComponentStatus
    ready: bool
    components: tuple[ComponentHealth, ...]
    queue_depth: int | None = None
    active_model_profile: str | None = None
    database_status: ComponentStatus | None = None
    checked_at: datetime


ReadinessProbe = Callable[[], bool | ComponentHealth]


class _LivePolicyAuthAdapter:
    """Wraps an AuthProvider so all mounted routers receive live role max_rows overrides."""

    def __init__(self, inner: AuthProvider, security_service: SecurityPolicyService) -> None:
        self._inner = inner
        self._security = security_service

    def authenticate(self, token: str | None) -> AuthContext:
        ctx = self._inner.authenticate(token)
        return self._security.apply_overrides(ctx)

    def token_expires_at(self, token: str | None) -> datetime | None:
        fn = getattr(self._inner, "token_expires_at", None)
        if callable(fn):
            res = fn(token)
            if isinstance(res, datetime):
                return res
        return None


def parse_connection_owners_env(raw: str | None) -> dict[str, tuple[str, ...]] | None:
    """Parse ``TRSQL_CONNECTION_OWNERS`` from JSON or ``conn=tenant1,tenant2;...`` syntax."""
    text = (raw or "").strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError("TRSQL_CONNECTION_OWNERS geçerli JSON olmalıdır.") from exc
        if not isinstance(loaded, dict) or not loaded:
            raise ConfigError("TRSQL_CONNECTION_OWNERS boş olmayan bir JSON nesnesi olmalıdır.")
        parsed: dict[str, tuple[str, ...]] = {}
        for conn_id, owners in loaded.items():
            if not isinstance(conn_id, str) or not conn_id.strip():
                raise ConfigError("TRSQL_CONNECTION_OWNERS geçersiz bağlantı kimliği içeriyor.")
            if isinstance(owners, str) and owners.strip():
                parsed[conn_id.strip()] = (owners.strip(),)
            elif (
                isinstance(owners, list) and owners and all(isinstance(o, str) and o.strip() for o in owners)
            ):
                parsed[conn_id.strip()] = tuple(o.strip() for o in owners)
            else:
                raise ConfigError(f"Bağlantı '{conn_id}' için geçerli kiracı sahipliği tanımlı değil.")
        return parsed

    parsed_pairs: dict[str, tuple[str, ...]] = {}
    for segment in text.split(";"):
        item = segment.strip()
        if not item:
            continue
        if "=" not in item:
            raise ConfigError("TRSQL_CONNECTION_OWNERS 'baglanti=kiraci1,kiraci2' biçiminde olmalıdır.")
        conn_id, raw_tenants = item.split("=", 1)
        tenants = tuple(t.strip() for t in raw_tenants.split(",") if t.strip())
        if not conn_id.strip() or not tenants:
            raise ConfigError("TRSQL_CONNECTION_OWNERS içinde boş bağlantı veya kiracı adı olamaz.")
        parsed_pairs[conn_id.strip()] = tenants
    return parsed_pairs or None


def evaluate_startup_check(
    *,
    deployment_mode: DeploymentMode,
    ownership_configured: bool,
    policies_configured: bool,
    auth_configured: bool,
    db_role_configured: bool,
    connection_registry_configured: bool,
) -> StartupCheck:
    """Evaluate startup readiness; production fails closed unless all security checks pass."""
    missing: list[str] = []
    if not auth_configured:
        missing.append("auth")
    if not connection_registry_configured:
        missing.append("connection_registry")
    if deployment_mode is DeploymentMode.PRODUCTION:
        if not ownership_configured:
            missing.append("ownership")
        if not policies_configured:
            missing.append("policies")
        if not db_role_configured:
            missing.append("db_role")
    return StartupCheck(
        deployment_mode=deployment_mode,
        ownership_configured=ownership_configured,
        policies_configured=policies_configured,
        auth_configured=auth_configured,
        db_role_configured=db_role_configured,
        connection_registry_configured=connection_registry_configured,
        ready=len(missing) == 0,
        missing_checks=tuple(missing),
    )


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if authorization[:7].lower() == "bearer ":
        return authorization[7:].strip() or None
    return None


def _resolve_knowledge_base(pipeline: Pipeline | None, explicit_knowledge: object | None) -> object | None:
    if explicit_knowledge is not None:
        return explicit_knowledge
    if pipeline is None:
        return None
    return getattr(pipeline.stages.knowledge, "_kb", None)


def create_app(
    pipeline: Pipeline,
    auth_provider: AuthProvider,
    *,
    auth_settings: AuthSettings | None = None,
    rate_limiter: RateLimiter | None = None,
    connection_owners: Mapping[str, str | Collection[str]] | None = None,
    max_payload_bytes: int = 16_384,
    metrics: MetricsCollector | None = None,
    auth_failure_limiter: RateLimiter | None = None,
    deployment_mode: DeploymentMode = DeploymentMode.DEVELOPMENT,
    fail_closed_ownership: bool | None = None,
    readiness_probes: Mapping[str, ReadinessProbe] | None = None,
    now: Callable[[], datetime] | None = None,
    approval_store: ExecutionApprovalStore | None = None,
    mandatory_hitl: bool | None = None,
    queue_depth_probe: Callable[[], int | None] | None = None,
    active_model_profile_probe: Callable[[], str | None] | None = None,
    connection_registry: ConnectionRegistry | None = None,
    connection_admin_service: ConnectionAdminService | None = None,
    governance_service: ApprovalWorkflowService | None = None,
    feedback_queue: FeedbackReviewQueue | None = None,
    audit_sink: InMemoryAuditSink | None = None,
    knowledge: object | None = None,
    role_policies: dict[str, RolePolicy] | None = None,
    studio_runtime: RuntimeControlService | None = None,
    studio_benchmarks: BenchmarkLabService | None = None,
    studio_release: ReleaseGateService | None = None,
    studio_security: SecurityPolicyService | None = None,
    runtime_settings: Settings | None = None,
) -> FastAPI:
    """Create the L1 FastAPI application with auth, rate limiting, ownership, and Studio V2 routes."""
    app = FastAPI(title="TRSQL", version="2.0.0")
    limiter = rate_limiter or RateLimiter(auth_settings)
    failures = auth_failure_limiter or RateLimiter(limit_per_minute=_AUTH_FAILURES_PER_MINUTE)
    approvals = approval_store or ExecutionApprovalStore()
    enforce_ownership = (
        deployment_mode is DeploymentMode.PRODUCTION
        if fail_closed_ownership is None
        else fail_closed_ownership
    )
    effective_mandatory_hitl = (
        mandatory_hitl
        if mandatory_hitl is not None
        else (deployment_mode is DeploymentMode.PRODUCTION and connection_registry is not None)
    )

    shared_audit = audit_sink
    if shared_audit is None and pipeline is not None:
        maybe_sink = getattr(pipeline.audit, "_sink", None)
        if isinstance(maybe_sink, InMemoryAuditSink):
            shared_audit = maybe_sink
    if shared_audit is None:
        shared_audit = InMemoryAuditSink()

    registry = connection_registry or ConnectionRegistry()
    if connection_registry is None and pipeline is not None:
        executor_adapter = getattr(pipeline.stages.executor, "adapter", None)
        if executor_adapter is not None:
            seed_registry_from_single_adapter(
                registry,
                adapter=executor_adapter,
                connection_owners=connection_owners,
            )

    default_factory = build_adapter_factory_from_env(runtime_settings)
    studio_conns = StudioConnectionService(
        registry=registry,
        default_factory=default_factory,
        connection_owners=connection_owners,
        enforce_ownership=enforce_ownership,
        audit_sink=shared_audit,
    )
    schema_service = StudioSchemaService(studio_conns)
    schema_cache = TenantSchemaCache()
    history_store = ScopedHistoryStore(audit_sink=shared_audit)

    plan_service: HitlPlanService | None = None
    dashboard_service: DashboardService | None = None
    if pipeline is not None:
        plan_store = PlanStore()

        def _on_exec(
            auth_ctx: AuthContext,
            req_id: object,
            conn_id: str,
            plan_h: str,
            schema_h: str,
            rep: object,
            appr: object,
            res: object,
        ) -> None:
            if dashboard_service is not None:
                from uuid import UUID

                from backend.core.contracts import ApprovedQuery, ExecutionResult, ResultReport

                if (
                    isinstance(req_id, UUID)
                    and isinstance(rep, ResultReport)
                    and isinstance(appr, ApprovedQuery)
                    and isinstance(res, ExecutionResult)
                ):
                    dashboard_service.record_execution(
                        auth=auth_ctx,
                        request_id=req_id,
                        connection_id=conn_id,
                        plan_hash=plan_h,
                        schema_hash=schema_h,
                        report=rep,
                        approved=appr,
                        execution_result=res,
                    )

        plan_service = HitlPlanService(
            pipeline=pipeline,
            connections=studio_conns,
            approvals=approvals,
            plan_store=plan_store,
            history_store=history_store,
            metrics=metrics,
            on_execution_complete=_on_exec,
        )
        dashboard_service = DashboardService(
            connections=studio_conns,
            plan_service=plan_service,
            audit_sink=shared_audit,
        )

    security_svc = studio_security or SecurityPolicyService(
        role_policies=role_policies,
        schema_cache=schema_cache,
        audit_sink=shared_audit,
        on_policy_change=(plan_service.invalidate_pending if plan_service is not None else None),
    )
    live_auth_provider = _LivePolicyAuthAdapter(auth_provider, security_svc)

    kb_obj = _resolve_knowledge_base(pipeline, knowledge)
    knowledge_svc = KnowledgeGovernanceService(knowledge_base=kb_obj, audit_sink=shared_audit)
    metrics_catalog_svc = MetricsCatalogService(
        knowledge_base=kb_obj,
        connections=studio_conns,
        schema_cache=schema_cache,
        audit_sink=shared_audit,
    )
    runtime_svc = studio_runtime or RuntimeControlService(
        queue_depth_probe=queue_depth_probe,
        audit_sink=shared_audit,
    )
    benchmark_svc = studio_benchmarks or BenchmarkLabService(audit_sink=shared_audit)
    audit_svc = AuditQueryService(audit_sink=shared_audit, metrics=metrics)
    release_svc = studio_release or ReleaseGateService(audit_sink=shared_audit)

    conn_admin_svc = connection_admin_service or ConnectionAdminService(
        registry=registry,
        default_factory=default_factory,
        audit_sink=shared_audit,
    )
    gov_svc = governance_service or ApprovalWorkflowService(audit_sink=shared_audit)
    fb_queue = feedback_queue or FeedbackReviewQueue()

    async def enforce_payload_size(request: Request) -> None:
        raw_len = request.headers.get("content-length")
        if raw_len is not None:
            try:
                if int(raw_len) > max_payload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="İstek boyutu izin verilen sınırı aşıyor.",
                    )
            except ValueError:
                pass
        raw_body = await request.body()
        if len(raw_body) > max_payload_bytes:
            raise HTTPException(
                status_code=413,
                detail="İstek boyutu izin verilen sınırı aşıyor.",
            )

    def current_user(request: Request, authorization: str | None = Header(default=None)) -> AuthContext:
        client_key = f"auth-fail:{request.client.host if request.client else 'unknown'}"
        wait = failures.retry_after(client_key)
        if wait is not None:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Çok fazla başarısız kimlik doğrulama denemesi; lütfen daha sonra tekrar deneyin.",
                headers={"Retry-After": str(wait)},
            )
        token = _extract_bearer_token(authorization)
        try:
            return live_auth_provider.authenticate(token)
        except AuthorizationError as exc:
            failures.check(client_key)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    def _check_rate_limit(auth: AuthContext) -> None:
        allowed, value = limiter.check_auth(auth)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="İstek limiti aşıldı; lütfen daha sonra tekrar deneyin.",
                headers={"Retry-After": str(value)},
            )

    def _validate_text_size(question: str) -> None:
        try:
            validate_request_size(question, max_payload_bytes=max_payload_bytes)
        except RequestTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    def authorize_request(body: QueryBody, auth: AuthContext) -> QueryRequest:
        _check_rate_limit(auth)
        _validate_text_size(body.question)
        try:
            check_connection_ownership(
                body.connection_id,
                auth,
                connection_owners,
                fail_closed=enforce_ownership,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return QueryRequest(
            question=body.question,
            connection_id=body.connection_id,
            session_id=body.session_id,
        )

    def _collect_health_snapshot() -> HealthSnapshot:
        timestamp = now() if now is not None else datetime.now(UTC)
        probes = dict(readiness_probes or {})
        if not probes:
            probes = {
                "pipeline": lambda: pipeline is not None,
                "ownership": lambda: (not enforce_ownership) or bool(connection_owners),
            }
        components: list[ComponentHealth] = []
        for comp_name in sorted(probes):
            probe = probes[comp_name]
            try:
                outcome = probe()
            except Exception:
                # Never leak exception tracebacks, DSNs, or local paths in health probes.
                components.append(
                    ComponentHealth(
                        name=comp_name,
                        status=ComponentStatus.UNAVAILABLE,
                        message="bileşen erişilemiyor",
                    )
                )
                continue
            if isinstance(outcome, ComponentHealth):
                components.append(outcome)
            elif outcome:
                components.append(ComponentHealth(name=comp_name, status=ComponentStatus.OK))
            else:
                components.append(
                    ComponentHealth(
                        name=comp_name,
                        status=ComponentStatus.UNAVAILABLE,
                        message="bileşen hazır değil",
                    )
                )

        all_ok = all(c.status is ComponentStatus.OK for c in components)
        any_degraded = any(c.status is ComponentStatus.DEGRADED for c in components)
        overall = (
            ComponentStatus.OK
            if all_ok
            else (ComponentStatus.DEGRADED if any_degraded else ComponentStatus.UNAVAILABLE)
        )
        db_comp = next((c for c in components if c.name == "database"), None)
        q_depth = queue_depth_probe() if queue_depth_probe is not None else None
        active_prof = active_model_profile_probe() if active_model_profile_probe is not None else None
        return HealthSnapshot(
            status=overall,
            ready=all_ok,
            components=tuple(components),
            queue_depth=q_depth,
            active_model_profile=active_prof,
            database_status=db_comp.status if db_comp is not None else None,
            checked_at=timestamp,
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready(response: Response) -> dict[str, object]:
        snap = _collect_health_snapshot()
        if not snap.ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "not_ready", "ready": False}
        return {"status": "ready", "ready": True}

    @app.get("/ready/details", response_model=HealthSnapshot)
    def ready_details(
        response: Response,
        auth: AuthContext = Depends(current_user),
    ) -> HealthSnapshot:
        roles_lower = {r.lower() for r in auth.roles}
        if "admin" not in roles_lower and "operator" not in roles_lower:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ayrıntılı hazır olma durumu için yetkili rol gerekir.",
            )
        snap = _collect_health_snapshot()
        if not snap.ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return snap

    @app.get("/metrics")
    def get_metrics(auth: AuthContext = Depends(current_user)) -> dict[str, object]:
        if "admin" not in {r.lower() for r in auth.roles}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Metrik uç noktası için yönetici (admin) yetkisi gereklidir.",
            )
        if metrics is None:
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
        snap = metrics.snapshot()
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

    @app.post("/v1/plan", response_model=PlanPreview, dependencies=[Depends(enforce_payload_size)])
    def plan(body: QueryBody, auth: AuthContext = Depends(current_user)) -> PlanPreview:
        request = authorize_request(body, auth)
        return pipeline.preview_plan(request, auth)

    @app.post("/v1/query", response_model=PipelineOutcome, dependencies=[Depends(enforce_payload_size)])
    def query(body: QueryBody, auth: AuthContext = Depends(current_user)) -> PipelineOutcome:
        if effective_mandatory_hitl:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Zorunlu insan onayı (HITL) etkin; doğrudan /v1/query yürütmesi kapalıdır.",
            )
        request = authorize_request(body, auth)
        return pipeline.run(request, auth)

    @app.post("/v1/plan/commit", dependencies=[Depends(enforce_payload_size)])
    def commit_plan(
        body: PlanCommitBody,
        auth: AuthContext = Depends(current_user),
    ) -> dict[str, str]:
        try:
            check_connection_ownership(
                body.connection_id,
                auth,
                connection_owners,
                fail_closed=enforce_ownership,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        ts = now() if now is not None else None
        if plan_service is not None:
            try:
                return plan_service.commit_v1_plan(
                    auth=auth,
                    connection_id=body.connection_id,
                    scope_hash=body.scope_hash,
                    dialect=body.dialect,
                    sql=body.sql,
                    now=ts,
                )
            except (AuthorizationError, SecurityViolation) as exc:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except PlanConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        tok = approvals.issue_approval(
            auth=auth,
            connection_id=body.connection_id,
            scope_hash=body.scope_hash,
            dialect=body.dialect,
            sql=body.sql,
            now=ts,
        )
        return {
            "token_id": tok.token_id,
            "sql_sha256": tok.sql_sha256,
            "scope_hash": tok.scope_hash,
            "policy_hash": tok.policy_hash,
            "expires_at": tok.expires_at.isoformat(),
        }

    @app.post(
        "/v1/query/approved",
        response_model=PipelineOutcome,
        dependencies=[Depends(enforce_payload_size)],
    )
    def query_approved(
        body: ApprovedQueryBody,
        auth: AuthContext = Depends(current_user),
    ) -> PipelineOutcome:
        request = authorize_request(
            QueryBody(
                question=body.question,
                connection_id=body.connection_id,
                session_id=body.session_id,
            ),
            auth,
        )
        ts = now() if now is not None else None
        if plan_service is not None:
            try:
                return plan_service.execute_v1_approved(
                    auth=auth,
                    token_id=body.token_id,
                    question=request.question,
                    connection_id=body.connection_id,
                    scope_hash=body.scope_hash,
                    expected_sql=body.expected_sql,
                    now=ts,
                )
            except (AuthorizationError, SecurityViolation) as exc:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        try:
            approvals.verify_and_consume(
                token_id=body.token_id,
                auth=auth,
                connection_id=body.connection_id,
                scope_hash=body.scope_hash,
                expected_sql=body.expected_sql,
                now=ts,
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return pipeline.run(request, auth)

    # Mount V1 governance/connections/feedback routers + Studio V2 router
    app.include_router(
        create_connections_router(conn_admin_svc, live_auth_provider, auth_failure_limiter=failures)
    )
    app.include_router(create_governance_router(gov_svc, live_auth_provider, auth_failure_limiter=failures))
    app.include_router(
        create_feedback_router(fb_queue, authenticate=live_auth_provider, auth_failure_limiter=failures)
    )
    app.include_router(
        create_studio_v2_router(
            current_user_dep=current_user,
            enforce_payload_dep=enforce_payload_size,
            check_rate_limit=_check_rate_limit,
            validate_text_size=_validate_text_size,
            auth_provider=live_auth_provider,
            connections=studio_conns,
            schema_service=schema_service,
            plan_service=plan_service,
            knowledge_service=knowledge_svc,
            metrics_catalog=metrics_catalog_svc,
            runtime_service=runtime_svc,
            security_service=security_svc,
            benchmark_service=benchmark_svc,
            audit_service=audit_svc,
            dashboard_service=dashboard_service,
            history_store=history_store,
            release_service=release_svc,
            metrics_collector=metrics,
            now=now,
        )
    )

    return app


def create_default_app() -> FastAPI:
    """Zero-argument FastAPI factory wired from TOML configs and environment variables."""
    mode = resolve_deployment_mode()
    config_path = os.environ.get("TRSQL_CONFIG", "").strip() or "configs/default.toml"
    settings = load_settings(config_path)
    adapter_override = os.environ.get("TRSQL_MODEL_ADAPTER", "").strip()
    effective_settings = (
        settings.model_copy(update={"model": settings.model.model_copy(update={"adapter": adapter_override})})
        if adapter_override
        else settings
    )

    connection_owners = parse_connection_owners_env(os.environ.get("TRSQL_CONNECTION_OWNERS"))
    policies_dir = os.environ.get("TRSQL_POLICIES_DIR", "").strip() or None
    effective_policies_dir = policies_dir or "security_policies"
    policies = load_role_policies(effective_policies_dir)

    oidc_jwks = os.environ.get("TRSQL_OIDC_JWKS", "").strip()
    auth_provider: AuthProvider
    if oidc_jwks:
        issuer = os.environ.get("TRSQL_OIDC_ISSUER", "").strip()
        audience = os.environ.get("TRSQL_OIDC_AUDIENCE", "").strip()
        if not issuer or not audience:
            raise ConfigError("OIDC için TRSQL_OIDC_ISSUER ve TRSQL_OIDC_AUDIENCE gereklidir.")
        auth_provider = OIDCAuthProvider(
            OIDCConfig(issuer=issuer, audience=audience, jwks_path=oidc_jwks),
            policies,
        )
    else:
        if mode is DeploymentMode.PRODUCTION:
            raise ConfigError("Üretim modunda OIDC/JWKS kimlik doğrulaması (TRSQL_OIDC_JWKS) zorunludur.")
        tokens_path = os.environ.get("TRSQL_TOKENS_FILE", "").strip() or None
        auth_provider = load_auth_provider(tokens_path=tokens_path, policies_dir=policies_dir)

    dialect = os.environ.get("TRSQL_DB_DIALECT", "").strip().lower()
    pg_dsn = os.environ.get("TRSQL_PG_DSN", "").strip()
    sqlite_path = os.environ.get("TRSQL_SQLITE_PATH", "").strip()
    db_role = os.environ.get("TRSQL_DB_ROLE", "").strip()
    db_role_ok = bool(db_role) or (dialect == "sqlite" and bool(sqlite_path))
    conn_registry_ok = bool(connection_owners) or (
        mode is not DeploymentMode.PRODUCTION and bool(sqlite_path or pg_dsn)
    )

    startup = evaluate_startup_check(
        deployment_mode=mode,
        ownership_configured=bool(connection_owners),
        policies_configured=bool(policies),
        auth_configured=True,
        db_role_configured=db_role_ok,
        connection_registry_configured=conn_registry_ok,
    )
    if not startup.ready:
        raise ConfigError(
            f"Üretim başlangıç kontrolü başarısız; eksik bileşenler: {', '.join(startup.missing_checks)}"
        )

    required_secrets = ("TRSQL_PG_DSN",) if (dialect == "postgres" or pg_dsn) else ()
    validate_runtime_config(
        effective_settings,
        mode=mode,
        has_ownership_map=bool(connection_owners),
        has_auth_provider=True,
        required_secret_envs=required_secrets,
    )

    hitl_env = os.environ.get("TRSQL_MANDATORY_HITL", "").strip().lower()
    if hitl_env in {"1", "true", "yes"}:
        mandatory_hitl = True
    elif hitl_env in {"0", "false", "no"}:
        if mode is DeploymentMode.PRODUCTION:
            raise ConfigError("Üretim modunda TRSQL_MANDATORY_HITL devre dışı bırakılamaz.")
        mandatory_hitl = False
    elif hitl_env:
        raise ConfigError(f"Geçersiz TRSQL_MANDATORY_HITL değeri: {hitl_env!r}")
    else:
        mandatory_hitl = mode is DeploymentMode.PRODUCTION

    metrics = MetricsCollector()
    shared_audit = InMemoryAuditSink()
    pipeline = build_pipeline_from_env(effective_settings, audit_sink=shared_audit, metrics=metrics)

    registry = ConnectionRegistry()
    adapter_obj = getattr(pipeline.stages.executor, "adapter", None)
    if adapter_obj is not None:
        secret_ref = "env:TRSQL_PG_DSN" if (dialect == "postgres" or pg_dsn) else "env:TRSQL_SQLITE_PATH"
        owners_for_seed = connection_owners or {"default": ("t-demo",)}
        seed_registry_from_single_adapter(
            registry,
            adapter=adapter_obj,
            connection_owners=owners_for_seed,
            secret_ref=secret_ref,
        )

    def _db_probe() -> ComponentHealth:
        if adapter_obj is None:
            return ComponentHealth(
                name="database",
                status=ComponentStatus.UNAVAILABLE,
                message="veritabanı bağdaştırıcısı yok",
            )
        try:
            adapter_obj.introspect()
            return ComponentHealth(name="database", status=ComponentStatus.OK)
        except Exception:
            return ComponentHealth(
                name="database",
                status=ComponentStatus.UNAVAILABLE,
                message="bileşen erişilemiyor",
            )

    probes: dict[str, ReadinessProbe] = {
        "database": _db_probe,
        "pipeline": lambda: True,
        "ownership": lambda: (mode is not DeploymentMode.PRODUCTION) or bool(connection_owners),
    }

    return create_app(
        pipeline,
        auth_provider,
        auth_settings=effective_settings.auth,
        connection_owners=connection_owners,
        metrics=metrics,
        deployment_mode=mode,
        fail_closed_ownership=(mode is DeploymentMode.PRODUCTION),
        readiness_probes=probes,
        mandatory_hitl=mandatory_hitl,
        active_model_profile_probe=lambda: (
            FIXED_MODEL_ID if effective_settings.model.fixed_core else effective_settings.model.adapter
        ),
        runtime_settings=effective_settings,
        connection_registry=registry,
        audit_sink=shared_audit,
        role_policies=policies,
    )


__all__ = [
    "ApprovedQueryBody",
    "AuthProvider",
    "ComponentHealth",
    "ComponentStatus",
    "HealthSnapshot",
    "PlanCommitBody",
    "QueryBody",
    "ReadinessProbe",
    "StartupCheck",
    "create_app",
    "create_default_app",
    "evaluate_startup_check",
    "parse_connection_owners_env",
]
