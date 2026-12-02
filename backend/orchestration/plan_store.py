"""Server-owned HITL Exact-SQL PlanStore, Execution, Explain & Validate service (Feature #1 & #5)."""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from backend.auth import compute_policy_hash, scope_schema
from backend.core import (
    ApprovedQuery,
    AuthContext,
    AuthorizationError,
    ConfigError,
    Dialect,
    ExecutionResult,
    OutcomeStatus,
    ParsedQuestion,
    PipelineOutcome,
    PlanApproveResponseV2,
    PlanPreviewDetailV2,
    PlanResponseV2,
    PlanStatusV2,
    QueryPlan,
    ReasoningMode,
    ResultReport,
    SecurityViolation,
    SessionTurnResponseV2,
    SQLCandidate,
    SqlExplainResponseV2,
    Verdict,
)
from backend.execution_engine import ExecutionEngine
from backend.observability import MetricsCollector
from backend.orchestration.approval import ExecutionApprovalStore
from backend.orchestration.conversation import ConversationConflictError, ConversationStateStore
from backend.orchestration.pipeline import REJECTED_MESSAGE, Pipeline, _build_prompt, _generate_single
from backend.orchestration.studio_connections import StudioConnectionService
from backend.orchestration.studio_history import ScopedHistoryStore
from backend.orchestration.voting import validate_with_context
from backend.sql_validator import screen_question_security
from backend.turkish_nlp import resolve_followup_delta


class PlanConflictError(ConfigError):
    """Raised on stale plan version, hash mismatch, replay, or expired plan."""


@dataclass
class StoredPlan:
    """Mutable server-side record tracking a single HITL plan lifecycle."""

    plan_id: str
    request_id: UUID
    tenant_id: str
    user_id: str
    connection_id: str
    dialect: Dialect
    version: int
    plan_hash: str
    scope_hash: str
    policy_hash: str
    canonical_sql: str
    sql_sha256: str
    status: PlanStatusV2
    parsed: ParsedQuestion | None
    query_plan: QueryPlan | None
    preview: PlanPreviewDetailV2
    clarification_questions: tuple[str, ...]
    error_message: str | None
    created_at: datetime
    expires_at: datetime
    question: str = ""
    schema_hash: str = ""
    approval_token_id: str | None = None
    session_id: str | None = None
    session_revision: int | None = None


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _compute_plan_hash(
    *,
    connection_id: str,
    dialect: Dialect,
    canonical_sql: str,
    scope_hash: str,
    policy_hash: str,
    version: int,
) -> str:
    payload = json.dumps(
        {
            "connection_id": connection_id,
            "dialect": dialect.value,
            "canonical_sql": canonical_sql,
            "scope_hash": scope_hash,
            "policy_hash": policy_hash,
            "version": version,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return _sha256_text(payload)


class PlanStore:
    """Thread-safe in-memory store for server-owned HITL plans."""

    def __init__(self, *, ttl_seconds: int = 600) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds pozitif olmalıdır.")
        self._ttl = timedelta(seconds=ttl_seconds)
        self._lock = threading.Lock()
        self._plans: dict[str, StoredPlan] = {}

    @property
    def ttl(self) -> timedelta:
        return self._ttl

    def put(self, plan: StoredPlan) -> None:
        with self._lock:
            self._plans[plan.plan_id] = plan

    def get(self, plan_id: str) -> StoredPlan | None:
        with self._lock:
            return self._plans.get(plan_id)

    def mark_stale(self, plan_id: str) -> StoredPlan | None:
        with self._lock:
            plan = self._plans.get(plan_id)
            if plan is None:
                return None
            plan.status = "stale"
            return plan

    def mark_all_stale(self) -> None:
        with self._lock:
            for plan in self._plans.values():
                if plan.status in ("preview_ready", "approved"):
                    plan.status = "stale"


ExecutionObserver = Callable[
    [AuthContext, UUID, str, str, str, ResultReport, ApprovedQuery, ExecutionResult],
    None,
]


class HitlPlanService:
    """Coordinates exact-SQL HITL planning, approval, execution, explain, and edit validation."""

    def __init__(
        self,
        *,
        pipeline: Pipeline,
        connections: StudioConnectionService,
        approvals: ExecutionApprovalStore,
        plan_store: PlanStore | None = None,
        conversation_store: ConversationStateStore | None = None,
        history_store: ScopedHistoryStore | None = None,
        metrics: MetricsCollector | None = None,
        on_execution_complete: ExecutionObserver | None = None,
    ) -> None:
        self._pipeline = pipeline
        self._connections = connections
        self._approvals = approvals
        self._plans = plan_store or PlanStore()
        self._conversations = conversation_store or ConversationStateStore()
        self._history = history_store
        self._metrics = metrics
        self._on_execution_complete = on_execution_complete
        self._lock = threading.Lock()

    @property
    def plan_store(self) -> PlanStore:
        return self._plans

    def invalidate_pending(self) -> None:
        """Mark all pending/approved plans stale (e.g., after RBAC policy update)."""
        self._plans.mark_all_stale()

    def _to_response(self, plan: StoredPlan) -> PlanResponseV2:
        return PlanResponseV2(
            plan_id=plan.plan_id,
            request_id=plan.request_id,
            version=plan.version,
            plan_hash=plan.plan_hash,
            scope_hash=plan.scope_hash,
            policy_hash=plan.policy_hash,
            sql_preview=plan.canonical_sql,
            preview=plan.preview,
            status=plan.status,
            clarification_questions=plan.clarification_questions,
            error_message=plan.error_message,
            session_id=plan.session_id,
            session_revision=plan.session_revision,
        )

    def create_plan(
        self,
        *,
        auth: AuthContext,
        question: str,
        connection_id: str,
        session_id: str | None = None,
        expected_session_revision: int | None = None,
        now: datetime | None = None,
    ) -> PlanResponseV2:
        """Run L1-L6 on ``question`` against target connection and store canonical SQL without L7 exec."""
        ts = now or datetime.now(UTC)
        _, full_schema, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, connection_id)
        scoped = scope_schema(full_schema, auth)
        scope_hash = scoped_v2.scope_hash
        policy_hash = compute_policy_hash(auth)
        rid = uuid4()

        session_rev: int | None = None
        if session_id is not None:
            conv = self._conversations.save_turn(
                session_id=session_id,
                auth=auth,
                connection_id=connection_id,
                scope_hash=scope_hash,
                expected_revision=expected_session_revision,
                now=ts,
            )
            session_rev = conv.revision

        stages = self._pipeline.stages
        audit = self._pipeline.audit
        audit.record(rid, auth, "received", "ok", question=question, mode="v2_plan")

        if self._pipeline.fail_closed_input_guard:
            hit = screen_question_security(question, schema=full_schema, auth=auth)
            if hit is not None:
                audit.record(rid, auth, "validate", "rejected", check="input_guard")
                if self._metrics is not None:
                    self._metrics.record_security_violation("input_guard")
                return self._store_terminal_rejected(
                    rid=rid,
                    auth=auth,
                    connection_id=connection_id,
                    dialect=full_schema.dialect,
                    scope_hash=scope_hash,
                    policy_hash=policy_hash,
                    schema_hash=scoped_v2.schema_hash,
                    question=question,
                    session_id=session_id,
                    session_rev=session_rev,
                    ts=ts,
                )

        parsed = stages.parser.parse(question)
        if parsed.is_ambiguous:
            if self._metrics is not None:
                self._metrics.record_clarification()
            questions = tuple(parsed.ambiguities) or ("Lütfen sorunuzu biraz daha netleştirin.",)
            plan_id = f"plan-{secrets.token_hex(8)}"
            p_hash = _compute_plan_hash(
                connection_id=connection_id,
                dialect=full_schema.dialect,
                canonical_sql="",
                scope_hash=scope_hash,
                policy_hash=policy_hash,
                version=1,
            )
            stored = StoredPlan(
                plan_id=plan_id,
                request_id=rid,
                tenant_id=auth.tenant_id,
                user_id=auth.user_id,
                connection_id=connection_id,
                dialect=full_schema.dialect,
                version=1,
                plan_hash=p_hash,
                scope_hash=scope_hash,
                policy_hash=policy_hash,
                canonical_sql="",
                sql_sha256=_sha256_text(""),
                status="needs_clarification",
                parsed=parsed,
                query_plan=None,
                preview=PlanPreviewDetailV2(explanation=" ".join(questions)),
                clarification_questions=questions,
                error_message=None,
                created_at=ts,
                expires_at=ts + self._plans.ttl,
                question=question,
                schema_hash=scoped_v2.schema_hash,
                session_id=session_id,
                session_revision=session_rev,
            )
            self._plans.put(stored)
            return self._to_response(stored)

        linked = stages.linker.link(parsed, scoped)
        knowledge = stages.knowledge.context_for(parsed, linked)
        query_plan = stages.planner.plan(parsed, linked, knowledge)

        # Deterministic semantic template check (if present & valid)
        canonical_approved: ApprovedQuery | None = None
        if self._pipeline.semantic_layer is not None:
            today_val = self._pipeline.today_fn() if self._pipeline.today_fn is not None else None
            match = self._pipeline.semantic_layer.resolve_template(
                parsed,
                linked,
                dialect=scoped.dialect,
                schema=scoped,
                denied_columns=auth.denied_columns,
                today=today_val,
            )
            if match is not None and match.bypass_llm:
                tmpl_cand = match.to_sql_candidate(attempt=1)
                tmpl_rep = validate_with_context(
                    stages.validator,
                    tmpl_cand,
                    full_schema,
                    auth,
                    knowledge=knowledge,
                    question=question,
                )
                if tmpl_rep.verdict is Verdict.REJECTED:
                    if self._metrics is not None:
                        self._metrics.record_security_violation("template")
                    return self._store_terminal_rejected(
                        rid=rid,
                        auth=auth,
                        connection_id=connection_id,
                        dialect=full_schema.dialect,
                        scope_hash=scope_hash,
                        policy_hash=policy_hash,
                        schema_hash=scoped_v2.schema_hash,
                        question=question,
                        session_id=session_id,
                        session_rev=session_rev,
                        ts=ts,
                    )
                if tmpl_rep.verdict is Verdict.APPROVED:
                    try:
                        canonical_approved = stages.policy.approve(tmpl_rep, auth)
                        audit.record(rid, auth, "generate", "template", attempt=0)
                    except SecurityViolation:
                        return self._store_terminal_rejected(
                            rid=rid,
                            auth=auth,
                            connection_id=connection_id,
                            dialect=full_schema.dialect,
                            scope_hash=scope_hash,
                            policy_hash=policy_hash,
                            schema_hash=scoped_v2.schema_hash,
                            question=question,
                            session_id=session_id,
                            session_rev=session_rev,
                            ts=ts,
                        )

        if canonical_approved is None:
            feedback: tuple[str, ...] = ()
            max_attempts = min(self._pipeline.retry_settings.max_attempts, 5)
            for attempt in range(1, max_attempts + 1):
                decision = (
                    self._pipeline.router.route(parsed, linked, prior_failures=attempt - 1)
                    if self._pipeline.router is not None
                    else None
                )
                prompt = _build_prompt(
                    stages.prompts,
                    query_plan,
                    scoped,
                    knowledge,
                    parsed,
                    feedback,
                    decision.mode if decision is not None else ReasoningMode.DIRECT,
                    denied_columns=auth.denied_columns,
                )
                candidate = _generate_single(stages.generator, prompt, scoped.dialect, attempt)
                audit.record(
                    rid,
                    auth,
                    "generate",
                    "ok",
                    model_id=candidate.model_id,
                    attempt=attempt,
                    latency_ms=candidate.latency_ms,
                )
                report = validate_with_context(
                    stages.validator,
                    candidate,
                    full_schema,
                    auth,
                    knowledge=knowledge,
                    question=question,
                )
                if report.verdict is Verdict.REJECTED:
                    if self._metrics is not None:
                        self._metrics.record_security_violation("validator")
                    return self._store_terminal_rejected(
                        rid=rid,
                        auth=auth,
                        connection_id=connection_id,
                        dialect=full_schema.dialect,
                        scope_hash=scope_hash,
                        policy_hash=policy_hash,
                        schema_hash=scoped_v2.schema_hash,
                        question=question,
                        session_id=session_id,
                        session_rev=session_rev,
                        ts=ts,
                    )
                if report.verdict is Verdict.REPAIRABLE:
                    feedback = tuple(f.message for f in report.failures)
                    continue
                try:
                    canonical_approved = stages.policy.approve(report, auth)
                    break
                except SecurityViolation:
                    return self._store_terminal_rejected(
                        rid=rid,
                        auth=auth,
                        connection_id=connection_id,
                        dialect=full_schema.dialect,
                        scope_hash=scope_hash,
                        policy_hash=policy_hash,
                        schema_hash=scoped_v2.schema_hash,
                        question=question,
                        session_id=session_id,
                        session_rev=session_rev,
                        ts=ts,
                    )

        if canonical_approved is None:
            return self._store_terminal_rejected(
                rid=rid,
                auth=auth,
                connection_id=connection_id,
                dialect=full_schema.dialect,
                scope_hash=scope_hash,
                policy_hash=policy_hash,
                schema_hash=scoped_v2.schema_hash,
                question=question,
                session_id=session_id,
                session_rev=session_rev,
                ts=ts,
                message="Geçerli bir sorgu planı üretilemedi; lütfen soruyu yeniden ifade edin.",
            )

        linked_cols = tuple(
            dict.fromkeys(f"{lnk.table}.{lnk.column}" for lnk in linked.links if lnk.column is not None)
        )
        preview = PlanPreviewDetailV2(
            tables=query_plan.tables,
            columns=linked_cols,
            metrics=tuple(f"{m.metric_id}@v{m.version}" for m in query_plan.metrics),
            explanation="Doğrulanmış SQL yürütme planı insan onayı için hazır.",
            rules=tuple(r.term for r in knowledge.rules),
            join_path=linked.join_path,
        )
        canonical_sql = canonical_approved.sql
        plan_id = f"plan-{secrets.token_hex(8)}"
        plan_hash = _compute_plan_hash(
            connection_id=connection_id,
            dialect=full_schema.dialect,
            canonical_sql=canonical_sql,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            version=1,
        )
        stored = StoredPlan(
            plan_id=plan_id,
            request_id=rid,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            dialect=full_schema.dialect,
            version=1,
            plan_hash=plan_hash,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            canonical_sql=canonical_sql,
            sql_sha256=_sha256_text(canonical_sql),
            status="preview_ready",
            parsed=parsed,
            query_plan=query_plan,
            preview=preview,
            clarification_questions=(),
            error_message=None,
            created_at=ts,
            expires_at=ts + self._plans.ttl,
            question=question,
            schema_hash=scoped_v2.schema_hash,
            session_id=session_id,
            session_revision=session_rev,
        )
        self._plans.put(stored)
        return self._to_response(stored)

    def _store_terminal_rejected(
        self,
        *,
        rid: UUID,
        auth: AuthContext,
        connection_id: str,
        dialect: Dialect,
        scope_hash: str,
        policy_hash: str,
        schema_hash: str,
        question: str,
        session_id: str | None,
        session_rev: int | None,
        ts: datetime,
        message: str = REJECTED_MESSAGE,
    ) -> PlanResponseV2:
        plan_id = f"plan-{secrets.token_hex(8)}"
        p_hash = _compute_plan_hash(
            connection_id=connection_id,
            dialect=dialect,
            canonical_sql="",
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            version=1,
        )
        stored = StoredPlan(
            plan_id=plan_id,
            request_id=rid,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            dialect=dialect,
            version=1,
            plan_hash=p_hash,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            canonical_sql="",
            sql_sha256=_sha256_text(""),
            status="rejected",
            parsed=None,
            query_plan=None,
            preview=PlanPreviewDetailV2(explanation=message),
            clarification_questions=(),
            error_message=message,
            created_at=ts,
            expires_at=ts + self._plans.ttl,
            question=question,
            schema_hash=schema_hash,
            session_id=session_id,
            session_revision=session_rev,
        )
        self._plans.put(stored)
        return self._to_response(stored)

    def validate_edited_sql(
        self,
        *,
        auth: AuthContext,
        connection_id: str,
        sql: str,
        base_plan_id: str | None = None,
        now: datetime | None = None,
    ) -> PlanResponseV2:
        """Validate edited SQL via L6 + policy into a fresh unexecuted HITL StoredPlan."""
        ts = now or datetime.now(UTC)
        base_id = base_plan_id.strip() if base_plan_id is not None else None
        if base_id is not None and not base_id:
            raise ValueError("Temel plan kimliği boş olamaz.")

        _, full_schema, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, connection_id)
        scope_hash = scoped_v2.scope_hash
        policy_hash = compute_policy_hash(auth)

        if base_id is not None:
            with self._lock:
                old_check = self._plans.get(base_id)
                if (
                    old_check is None
                    or old_check.tenant_id != auth.tenant_id
                    or old_check.user_id != auth.user_id
                ):
                    raise AuthorizationError("Temel plan bulunamadı veya başka bir kullanıcı/kiracıya ait.")

        candidate = SQLCandidate(
            sql=sql,
            dialect=full_schema.dialect,
            model_id="sql_editor_user_edit",
            attempt=1,
        )
        report = self._pipeline.stages.validator.validate(candidate, full_schema, auth)
        if report.verdict is Verdict.REJECTED:
            raise SecurityViolation(REJECTED_MESSAGE)
        if report.verdict is Verdict.REPAIRABLE:
            msg = "; ".join(f.message for f in report.failures) or "SQL sözdizimi veya şema hatası."
            raise ValueError(msg)

        approved = self._pipeline.stages.policy.approve(report, auth)
        canonical_sql = approved.sql
        plan_id = f"plan-{secrets.token_hex(8)}"
        plan_hash = _compute_plan_hash(
            connection_id=connection_id,
            dialect=full_schema.dialect,
            canonical_sql=canonical_sql,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            version=1,
        )
        tables = tuple(
            sorted(
                {
                    t.name
                    for t in scope_schema(full_schema, auth).tables
                    if t.name.lower() in canonical_sql.lower()
                }
            )
        )
        stored = StoredPlan(
            plan_id=plan_id,
            request_id=uuid4(),
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            dialect=full_schema.dialect,
            version=1,
            plan_hash=plan_hash,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            canonical_sql=canonical_sql,
            sql_sha256=_sha256_text(canonical_sql),
            status="preview_ready",
            parsed=None,
            query_plan=None,
            preview=PlanPreviewDetailV2(
                tables=tables,
                columns=(),
                metrics=(),
                explanation="Düzenlenmiş SQL güvenlik ve politika doğrulamasından geçti; onay bekliyor.",
            ),
            clarification_questions=(),
            error_message=None,
            created_at=ts,
            expires_at=ts + self._plans.ttl,
            question="Düzenlenmiş SQL sorgusu",
            schema_hash=scoped_v2.schema_hash,
        )
        with self._lock:
            if base_id is not None:
                old = self._plans.get(base_id)
                if old is None or old.tenant_id != auth.tenant_id or old.user_id != auth.user_id:
                    raise AuthorizationError("Temel plan bulunamadı veya başka bir kullanıcı/kiracıya ait.")
                if old.status in ("preview_ready", "approved", "needs_clarification"):
                    self._plans.mark_stale(base_id)
                if old.approval_token_id:
                    self._approvals.revoke_token(old.approval_token_id)
            self._plans.put(stored)
        return self._to_response(stored)

    def explain_sql(
        self,
        *,
        auth: AuthContext,
        connection_id: str,
        sql: str,
        now: datetime | None = None,
    ) -> SqlExplainResponseV2:
        """Validate SQL via L6 + policy and run non-executing EXPLAIN on the target adapter."""
        ts = now or datetime.now(UTC)
        stripped = sql.strip()
        upper_head = stripped.upper()
        if upper_head.startswith("EXPLAIN") or "ANALYZE" in upper_head.split()[:3]:
            raise SecurityViolation(
                "Doğrudan EXPLAIN/EXPLAIN ANALYZE ifadesi desteklenmez; yalnızca SELECT sorgusu gönderin."
            )

        adapter = self._connections.resolve_adapter(auth, connection_id)
        _, full_schema, _, _ = self._connections.resolve_scoped_schema(auth, connection_id)
        candidate = SQLCandidate(
            sql=stripped,
            dialect=full_schema.dialect,
            model_id="sql_explain_probe",
            attempt=1,
        )
        report = self._pipeline.stages.validator.validate(candidate, full_schema, auth)
        if report.verdict is Verdict.REJECTED:
            raise SecurityViolation(REJECTED_MESSAGE)
        if report.verdict is Verdict.REPAIRABLE:
            msg = "; ".join(f.message for f in report.failures) or "SQL doğrulamadan geçemedi."
            raise ValueError(msg)
        approved = self._pipeline.stages.policy.approve(report, auth)
        plan_text = ExecutionEngine(adapter).explain(approved)
        return SqlExplainResponseV2(
            connection_id=connection_id,
            dialect=full_schema.dialect,
            explain_plan_text=plan_text,
            is_read_only=True,
            checked_at=ts,
        )

    def approve_plan(
        self,
        *,
        auth: AuthContext,
        plan_id: str,
        expected_version: int,
        expected_plan_hash: str,
        expected_scope_hash: str,
        now: datetime | None = None,
    ) -> PlanApproveResponseV2:
        """Verify ownership, hashes, version, and live policy/scope before issuing single-use token."""
        ts = now or datetime.now(UTC)
        current_policy_hash = compute_policy_hash(auth)

        with self._lock:
            plan = self._plans.get(plan_id)
            if plan is None:
                raise KeyError(f"Plan bulunamadı: {plan_id}")
            if plan.tenant_id != auth.tenant_id or plan.user_id != auth.user_id:
                raise AuthorizationError("Başka bir kullanıcı veya kiracıya ait plan onaylanamaz.")
            if plan.status == "rejected":
                raise AuthorizationError("Güvenlik nedeniyle reddedilen plan onaylanamaz.")
            if ts >= plan.expires_at or plan.status != "preview_ready":
                plan.status = "stale"
                raise PlanConflictError("Plan durumu onay için uygun değil veya süresi dolmuş.")
            if (
                plan.version != expected_version
                or plan.plan_hash != expected_plan_hash
                or plan.scope_hash != expected_scope_hash
            ):
                raise PlanConflictError("Plan sürümü veya kapsam özeti uyuşmuyor; planı yenileyin.")

            _, _, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, plan.connection_id)
            if plan.policy_hash != current_policy_hash or scoped_v2.scope_hash != plan.scope_hash:
                plan.status = "stale"
                raise PlanConflictError("Yetki politikası veya şema kapsamı değişti; yeni plan oluşturun.")

            token = self._approvals.issue_approval(
                auth=auth,
                connection_id=plan.connection_id,
                scope_hash=plan.scope_hash,
                dialect=plan.dialect,
                sql=plan.canonical_sql,
                now=ts,
            )
            plan.status = "approved"
            plan.approval_token_id = token.token_id

        return PlanApproveResponseV2(
            approval_token=token.token_id,
            plan_id=plan.plan_id,
            sql_sha256=token.sql_sha256,
            scope_hash=token.scope_hash,
            policy_hash=token.policy_hash,
            expires_at=token.expires_at,
            status="approved",
        )

    def execute_plan(
        self,
        *,
        auth: AuthContext,
        plan_id: str,
        approval_token: str,
        now: datetime | None = None,
    ) -> PipelineOutcome:
        """Consume single-use approval token, revalidate via L6, execute exact SQL on L7 (zero LLM)."""
        ts = now or datetime.now(UTC)
        with self._lock:
            plan = self._plans.get(plan_id)
            if plan is None:
                raise KeyError(f"Plan bulunamadı: {plan_id}")
            if plan.tenant_id != auth.tenant_id or plan.user_id != auth.user_id:
                raise AuthorizationError("Başka bir kullanıcı veya kiracıya ait plan yürütülemez.")
            if plan.status != "approved" or plan.approval_token_id != approval_token:
                raise PlanConflictError("Onay belirteci geçersiz, tüketilmiş veya plan güncel değil.")
            connection_id = plan.connection_id

        _, full_schema, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, connection_id)
        with self._lock:
            plan = self._plans.get(plan_id)
            if plan is None:
                raise KeyError(f"Plan bulunamadı: {plan_id}")
            if plan.status != "approved" or plan.approval_token_id != approval_token:
                raise PlanConflictError("Onay belirteci geçersiz, tüketilmiş veya plan güncel değil.")
            try:
                token = self._approvals.verify_and_consume(
                    token_id=approval_token,
                    auth=auth,
                    connection_id=plan.connection_id,
                    scope_hash=scoped_v2.scope_hash,
                    expected_sql=plan.canonical_sql,
                    expected_dialect=plan.dialect,
                    now=ts,
                )
            except (SecurityViolation, AuthorizationError) as exc:
                if plan.status == "approved":
                    self._plans.mark_stale(plan_id)
                raise PlanConflictError(str(exc)) from exc

            plan.status = "consumed"

        candidate = SQLCandidate(
            sql=token.sql,
            dialect=token.dialect,
            model_id="approved_execution_plan",
            attempt=1,
        )
        report = self._pipeline.stages.validator.validate(candidate, full_schema, auth)
        if report.verdict is not Verdict.APPROVED:
            raise SecurityViolation(REJECTED_MESSAGE)

        approved = self._pipeline.stages.policy.approve(report, auth)
        if approved.sql != token.sql:
            raise PlanConflictError(
                "Politika kısıtları onay sonrasında değiştiği için SQL yeniden yazılamaz; "
                "yeni plan oluşturun."
            )

        adapter = self._connections.resolve_adapter(auth, plan.connection_id)
        result = ExecutionEngine(adapter).run(approved)

        parsed = plan.parsed or self._pipeline.stages.parser.parse(plan.question or "Onaylı SQL sorgusu")
        qplan = plan.query_plan or QueryPlan(
            intent=parsed.intent,
            tables=plan.preview.tables,
            limit=approved.max_rows,
        )
        res_report = self._pipeline.stages.results.build(parsed, qplan, approved, result)

        self._pipeline.audit.record(
            plan.request_id,
            auth,
            "execute_approved",
            "ok",
            rows=result.row_count,
            plan_id=plan.plan_id,
        )
        if self._metrics is not None:
            self._metrics.record_outcome(OutcomeStatus.ANSWERED)
        if self._history is not None:
            self._history.record_execution(
                auth=auth,
                request_id=str(plan.request_id),
                question=plan.question or res_report.title,
                connection_id=plan.connection_id,
                plan_hash=plan.plan_hash,
                now=ts,
            )
        if self._on_execution_complete is not None:
            self._on_execution_complete(
                auth,
                plan.request_id,
                plan.connection_id,
                plan.plan_hash,
                plan.schema_hash or scoped_v2.schema_hash,
                res_report,
                approved,
                result,
            )

        return PipelineOutcome(
            request_id=plan.request_id,
            status=OutcomeStatus.ANSWERED,
            attempts=1,
            report=res_report,
        )

    def run_session_turn(
        self,
        *,
        auth: AuthContext,
        session_id: str,
        question: str,
        connection_id: str,
        expected_revision: int,
        now: datetime | None = None,
    ) -> SessionTurnResponseV2:
        """Advance a multi-turn conversation session with CAS revision lock and return a new HITL plan."""
        ts = now or datetime.now(UTC)
        _, _, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, connection_id)
        effective_question = question
        if expected_revision > 0:
            prev_state = self._conversations.load(
                session_id,
                auth,
                connection_id=connection_id,
                scope_hash=scoped_v2.scope_hash,
                now=ts,
            )
            if prev_state.revision != expected_revision:
                raise ConversationConflictError("Oturum sürüm çakışması.")
            if prev_state.last_approved_plan is not None:
                delta = resolve_followup_delta(question)
                if not delta.needs_clarification and delta.target_location:
                    effective_question = f"{question} ({delta.target_location})"

        plan_resp = self.create_plan(
            auth=auth,
            question=effective_question,
            connection_id=connection_id,
            session_id=session_id,
            expected_session_revision=expected_revision,
            now=ts,
        )
        return SessionTurnResponseV2(
            session_id=session_id,
            revision=plan_resp.session_revision or (expected_revision + 1),
            status=plan_resp.status,
            plan=plan_resp,
            outcome=None,
        )

    def commit_v1_plan(
        self,
        *,
        auth: AuthContext,
        connection_id: str,
        scope_hash: str,
        dialect: Dialect,
        sql: str,
        now: datetime | None = None,
    ) -> dict[str, str]:
        """Harden ``POST /v1/plan/commit``: verify scope_hash + validate SQL via L6 & PolicyEngine."""
        ts = now or datetime.now(UTC)
        _, full_schema, _, scoped_v2 = self._connections.resolve_scoped_schema(auth, connection_id)
        if scoped_v2.scope_hash != scope_hash:
            raise PlanConflictError("Kapsam özeti (scope_hash) sunucu kapsamıyla eşleşmiyor.")

        candidate = SQLCandidate(sql=sql, dialect=dialect, model_id="v1_plan_commit", attempt=1)
        report = self._pipeline.stages.validator.validate(candidate, full_schema, auth)
        if report.verdict is Verdict.REJECTED:
            raise SecurityViolation(REJECTED_MESSAGE)
        if report.verdict is Verdict.REPAIRABLE:
            msg = "; ".join(f.message for f in report.failures) or "SQL doğrulamadan geçemedi."
            raise ValueError(msg)
        self._pipeline.stages.policy.approve(report, auth)

        tok = self._approvals.issue_approval(
            auth=auth,
            connection_id=connection_id,
            scope_hash=scope_hash,
            dialect=dialect,
            sql=sql,
            now=ts,
        )
        return {
            "token_id": tok.token_id,
            "sql_sha256": tok.sql_sha256,
            "scope_hash": tok.scope_hash,
            "policy_hash": tok.policy_hash,
            "expires_at": tok.expires_at.isoformat(),
        }

    def execute_v1_approved(
        self,
        *,
        auth: AuthContext,
        token_id: str,
        question: str,
        connection_id: str,
        scope_hash: str,
        expected_sql: str | None = None,
        now: datetime | None = None,
    ) -> PipelineOutcome:
        """Harden ``POST /v1/query/approved``: execute committed ``token.sql`` via L6->L7->L8 (no LLM)."""
        ts = now or datetime.now(UTC)
        token = self._approvals.verify_and_consume(
            token_id=token_id,
            auth=auth,
            connection_id=connection_id,
            scope_hash=scope_hash,
            expected_sql=expected_sql,
            now=ts,
        )
        _, full_schema, _, _ = self._connections.resolve_scoped_schema(auth, connection_id)
        adapter = self._connections.resolve_adapter(auth, connection_id)
        candidate = SQLCandidate(
            sql=token.sql,
            dialect=token.dialect,
            model_id="approved_execution_plan",
            attempt=1,
        )
        report = self._pipeline.stages.validator.validate(candidate, full_schema, auth)
        if report.verdict is not Verdict.APPROVED:
            raise SecurityViolation(REJECTED_MESSAGE)
        approved = self._pipeline.stages.policy.approve(report, auth)
        result = ExecutionEngine(adapter).run(approved)

        parsed = self._pipeline.stages.parser.parse(question)
        qplan = QueryPlan(intent=parsed.intent, tables=(), limit=approved.max_rows)
        res_report = self._pipeline.stages.results.build(parsed, qplan, approved, result)
        rid = uuid4()
        self._pipeline.audit.record(rid, auth, "execute_v1_approved", "ok", rows=result.row_count)
        if self._metrics is not None:
            self._metrics.record_outcome(OutcomeStatus.ANSWERED)
        return PipelineOutcome(
            request_id=rid,
            status=OutcomeStatus.ANSWERED,
            attempts=1,
            report=res_report,
        )


__all__ = [
    "ExecutionObserver",
    "HitlPlanService",
    "PlanConflictError",
    "PlanStore",
    "StoredPlan",
]
