"""FastAPI application factory (L1 — API & Security Gateway)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Collection, Mapping
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from backend.api.connections import ConnectionAdminService, create_connections_router
from backend.api.feedback import FeedbackReviewQueue, create_feedback_router
from backend.api.governance import ApprovalWorkflowService, create_governance_router
from backend.api.rate_limit import (
    RateLimiter,
    RequestTooLargeError,
    check_connection_ownership,
    validate_request_size,
)
from backend.auth import OIDCAuthProvider, OIDCConfig, load_auth_provider, load_role_policies
from backend.core.config import (
    AuthSettings,
    DeploymentMode,
    load_settings,
    resolve_deployment_mode,
    validate_runtime_config,
)
from backend.core.contracts import AuthContext, Contract, OutcomeStatus, PipelineOutcome, QueryRequest
from backend.core.errors import AuthorizationError, ConfigError, SecurityViolation
from backend.observability import MetricsCollector
from backend.orchestration import (
    ExecutionApprovalStore,
    Pipeline,
    PlanPreview,
    build_connection_pipelines_from_env,
    build_pipeline_from_env,
    parse_connections_env,
)


class AuthProvider(Protocol):
    def authenticate(self, token: str | None) -> AuthContext: ...


_AUTH_FAILURES_PER_MINUTE = 10


class QueryBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    session_id: str | None = None


class PlanCommitBody(BaseModel):
    """Ask the server to plan, generate and validate SQL for human approval.

    The client never supplies SQL or a scope hash: both are server-owned (ADR-0024).
    """

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    connection_id: str = Field(min_length=1)
    session_id: str | None = None


class PlanCommitResponse(BaseModel):
    """Server-committed SQL awaiting approval, or the reason no plan could be committed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: str
    status: OutcomeStatus
    token_id: str | None = None
    sql: str | None = None
    sql_sha256: str | None = None
    scope_hash: str | None = None
    expires_at: str | None = None
    clarification: str | None = None
    reason: str | None = None


class ApprovedQueryBody(BaseModel):
    """Execute a committed plan by its opaque token; the server runs the stored SQL only."""

    model_config = ConfigDict(extra="forbid")

    token_id: str = Field(min_length=1, max_length=256)
    connection_id: str = Field(min_length=1)
    expected_sql_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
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
    checked_at: datetime


ReadinessProbe = Callable[[], bool | ComponentHealth]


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
    pipelines: Mapping[str, Pipeline] | None = None,
    bound_connection_ids: Collection[str] | None = None,
    require_approval: bool = False,
    governance: ApprovalWorkflowService | None = None,
    feedback: FeedbackReviewQueue | None = None,
    connection_admin: ConnectionAdminService | None = None,
) -> FastAPI:
    """Create the L1 FastAPI application with auth, rate limiting, ownership, and HITL plan routes.

    Authenticated requests are limited per ``tenant:user``. Failed authentication
    attempts are limited per client address *before* the token is checked, so
    bearer tokens cannot be brute-forced (``auth_failure_limiter``, default 10/min).

    ``connection_id`` resolution fails closed: with ``pipelines`` each ID maps to the
    pipeline that owns that database adapter; otherwise ``bound_connection_ids`` (when
    given) lists the IDs the single pipeline serves. ``require_approval`` closes the
    direct ``/v1/query`` route so every execution goes through a committed plan.
    Governance, feedback and connection-admin routers are mounted only when their
    services are passed, and share this app's authentication and throttling.
    """
    app = FastAPI(title="TRSQL", version="1.0.0")
    limiter = rate_limiter or RateLimiter(auth_settings)
    failures = auth_failure_limiter or RateLimiter(limit_per_minute=_AUTH_FAILURES_PER_MINUTE)
    approvals = approval_store or ExecutionApprovalStore()
    pipeline_map = dict(pipelines) if pipelines is not None else None
    bound_ids = frozenset(bound_connection_ids) if bound_connection_ids is not None else None
    enforce_ownership = (
        deployment_mode is DeploymentMode.PRODUCTION
        if fail_closed_ownership is None
        else fail_closed_ownership
    )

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
            return auth_provider.authenticate(token)
        except AuthorizationError as exc:
            failures.check(client_key)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    def resolve_pipeline(connection_id: str) -> Pipeline:
        """Return the pipeline bound to ``connection_id``; never fall back to another database."""
        if pipeline_map is not None:
            selected = pipeline_map.get(connection_id)
            if selected is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Bilinmeyen veya yetkisiz bağlantı kimliği.",
                )
            return selected
        if bound_ids is not None and connection_id not in bound_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bilinmeyen veya yetkisiz bağlantı kimliği.",
            )
        return pipeline

    def authorize_request(body: QueryBody, auth: AuthContext) -> QueryRequest:
        allowed, value = limiter.check_auth(auth)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="İstek limiti aşıldı; lütfen daha sonra tekrar deneyin.",
                headers={"Retry-After": str(value)},
            )
        try:
            validate_request_size(body.question, max_payload_bytes=max_payload_bytes)
        except RequestTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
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
        return HealthSnapshot(
            status=overall,
            ready=all_ok,
            components=tuple(components),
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
        if "admin" not in auth.roles and "operator" not in auth.roles:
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
        # Security counters reveal attack activity across all tenants: anonymous
        # callers and ordinary analysts must not read them.
        if "admin" not in auth.roles and "operator" not in auth.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Genel metrikler için yönetici veya operatör rolü gerekir.",
            )
        if metrics is None:
            return {"enabled": False}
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
        return resolve_pipeline(body.connection_id).preview_plan(request, auth)

    @app.post("/v1/query", response_model=PipelineOutcome, dependencies=[Depends(enforce_payload_size)])
    def query(body: QueryBody, auth: AuthContext = Depends(current_user)) -> PipelineOutcome:
        request = authorize_request(body, auth)
        selected = resolve_pipeline(body.connection_id)
        if require_approval:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu dağıtımda sorgular yalnız onaylanmış plan üzerinden çalıştırılabilir.",
            )
        return selected.run(request, auth)

    @app.post(
        "/v1/plan/commit",
        response_model=PlanCommitResponse,
        dependencies=[Depends(enforce_payload_size)],
    )
    def commit_plan(
        body: PlanCommitBody,
        auth: AuthContext = Depends(current_user),
    ) -> PlanCommitResponse:
        request = authorize_request(
            QueryBody(question=body.question, connection_id=body.connection_id, session_id=body.session_id),
            auth,
        )
        selected = resolve_pipeline(body.connection_id)
        prepared = selected.prepare(request, auth)
        if prepared.status is not OutcomeStatus.ANSWERED or prepared.sql is None or prepared.dialect is None:
            return PlanCommitResponse(
                request_id=str(prepared.request_id),
                status=prepared.status,
                clarification=prepared.clarification,
                reason=prepared.reason,
            )
        scope = prepared.scope_hash or selected.scope_hash(auth, body.connection_id)
        ts = now() if now is not None else None
        tok = approvals.issue_approval(
            auth=auth,
            connection_id=body.connection_id,
            scope_hash=scope,
            dialect=prepared.dialect,
            sql=prepared.sql,
            question=body.question,
            now=ts,
        )
        return PlanCommitResponse(
            request_id=str(prepared.request_id),
            status=prepared.status,
            token_id=tok.token_id,
            sql=tok.sql,
            sql_sha256=tok.sql_sha256,
            scope_hash=tok.scope_hash,
            expires_at=tok.expires_at.isoformat(),
        )

    @app.post(
        "/v1/query/approved",
        response_model=PipelineOutcome,
        dependencies=[Depends(enforce_payload_size)],
    )
    def query_approved(
        body: ApprovedQueryBody,
        auth: AuthContext = Depends(current_user),
    ) -> PipelineOutcome:
        allowed, value = limiter.check_auth(auth)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="İstek limiti aşıldı; lütfen daha sonra tekrar deneyin.",
                headers={"Retry-After": str(value)},
            )
        try:
            check_connection_ownership(
                body.connection_id,
                auth,
                connection_owners,
                fail_closed=enforce_ownership,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        selected = resolve_pipeline(body.connection_id)
        ts = now() if now is not None else None
        try:
            token = approvals.verify_and_consume(
                token_id=body.token_id,
                auth=auth,
                connection_id=body.connection_id,
                scope_hash=selected.scope_hash(auth, body.connection_id),
                expected_sql_sha256=body.expected_sql_sha256,
                now=ts,
            )
        except (AuthorizationError, SecurityViolation) as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        request = QueryRequest(
            question=token.question,
            connection_id=body.connection_id,
            session_id=body.session_id,
        )
        return selected.execute_committed(request, auth, sql=token.sql, dialect=token.dialect)

    if governance is not None:
        app.include_router(create_governance_router(governance, auth_provider, auth_dependency=current_user))
    if feedback is not None:
        app.include_router(
            create_feedback_router(feedback, authenticate=auth_provider, auth_dependency=current_user)
        )
    if connection_admin is not None:
        app.include_router(
            create_connections_router(connection_admin, auth_provider, auth_dependency=current_user)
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
    connections_spec = parse_connections_env(os.environ.get("TRSQL_CONNECTIONS"))
    bound_connection_id = os.environ.get("TRSQL_CONNECTION_ID", "").strip() or None
    require_approval = os.environ.get("TRSQL_REQUIRE_APPROVAL", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    bound_ids: frozenset[str] | None = None
    if connections_spec is None:
        if bound_connection_id is not None:
            bound_ids = frozenset({bound_connection_id})
        elif connection_owners is not None and len(connection_owners) == 1:
            bound_ids = frozenset(connection_owners)
        elif connection_owners is not None:
            # A single database adapter can never serve several connection IDs honestly.
            raise ConfigError(
                "TRSQL_CONNECTION_OWNERS birden çok bağlantı tanımlıyor ancak tek veritabanı "
                "yapılandırılmış; TRSQL_CONNECTION_ID veya TRSQL_CONNECTIONS ayarlayın."
            )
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
    if connections_spec is not None:
        db_role_ok = db_role_ok or all(spec["dialect"] == "sqlite" for spec in connections_spec.values())
    conn_registry_ok = bool(connection_owners) or (
        mode is not DeploymentMode.PRODUCTION and bool(sqlite_path or pg_dsn or connections_spec)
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

    if connections_spec is not None:
        required_secrets: tuple[str, ...] = tuple(
            spec["dsn_env"] for spec in connections_spec.values() if spec["dialect"] == "postgres"
        )
    else:
        required_secrets = ("TRSQL_PG_DSN",) if (dialect == "postgres" or pg_dsn) else ()
    validate_runtime_config(
        effective_settings,
        mode=mode,
        has_ownership_map=bool(connection_owners),
        has_auth_provider=True,
        required_secret_envs=required_secrets,
    )

    metrics = MetricsCollector()
    pipelines: dict[str, Pipeline] | None = None
    if connections_spec is not None:
        pipelines = build_connection_pipelines_from_env(effective_settings, connections_spec, metrics=metrics)
        pipeline = next(iter(pipelines.values()))
    else:
        pipeline = build_pipeline_from_env(effective_settings, metrics=metrics)

    # Governance and feedback stores are in-memory only; production needs the approved
    # persistent metadata store (FC-03) before these routes are exposed there.
    dev_stores = mode is not DeploymentMode.PRODUCTION

    return create_app(
        pipeline,
        auth_provider,
        auth_settings=effective_settings.auth,
        connection_owners=connection_owners,
        metrics=metrics,
        deployment_mode=mode,
        fail_closed_ownership=(mode is DeploymentMode.PRODUCTION),
        pipelines=pipelines,
        bound_connection_ids=bound_ids,
        require_approval=require_approval,
        governance=ApprovalWorkflowService() if dev_stores else None,
        feedback=FeedbackReviewQueue() if dev_stores else None,
    )
