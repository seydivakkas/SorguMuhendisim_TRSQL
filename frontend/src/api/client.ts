import type {
  ApprovalTokenV2,
  ApprovedQueryV1Request,
  ApprovePlanV2Request,
  AuditFilterParams,
  AuditView,
  AuthIdentity,
  BenchmarkRunRecord,
  CancelBenchmarkV2Response,
  ComparisonView,
  ConnectionListItem,
  ConnectionView,
  CreateConnectionV2Request,
  CreateExportV2Request,
  CreatePlanV2Request,
  DashboardDrilldownV2Request,
  DashboardView,
  ExecutePlanV2Request,
  ExperimentView,
  ExportArtifact,
  HealthResponse,
  HealthView,
  HistoryClearV2Response,
  HistoryView,
  KnowledgeDocItem,
  KnowledgeTransitionV2Request,
  KnowledgeView,
  LaunchBenchmarkV2Request,
  MetricActivateV2Request,
  MetricItemView,
  MetricsSnapshotView,
  MetricView,
  PipelineOutcome,
  PlanCommitV1Request,
  PlanCommitV1Response,
  PlanPreview,
  PlanV2Preview,
  PolicyView,
  QueryBody,
  ReadinessResponse,
  ReleaseActionV2Request,
  ReleaseActionV2Response,
  RoleScopeSummary,
  RuntimeSwapV2Request,
  RuntimeView,
  SchemaGraphView,
  SchemaView,
  SelectConnectionV2Response,
  SessionTurnV2Request,
  SessionTurnV2Response,
  SettingsView,
  SqlExplainV2Request,
  SqlExplainV2Response,
  SqlValidateV2Request,
  UpdateRoleMaxRowsV2Request,
} from "../types/contracts";
import {
  isRecord,
  parseApprovalTokenV2,
  parseAuditView,
  parseAuthIdentity,
  parseBenchmarkRunFromLaunch,
  parseCancelBenchmarkV2Response,
  parseComparisonView,
  parseConnectionItemFromCreate,
  parseConnectionView,
  parseDashboardView,
  parseExperimentView,
  parseExportArtifact,
  parseHealthResponse,
  parseHealthView,
  parseHistoryClearV2Response,
  parseHistoryView,
  parseKnowledgeDocFromTransition,
  parseKnowledgeView,
  parseMetricItemFromActivation,
  parseMetricsSnapshotView,
  parseMetricView,
  parsePipelineOutcome,
  parsePlanCommitV1Response,
  parsePlanPreview,
  parsePlanV2Preview,
  parsePolicyView,
  parseReadinessResponse,
  parseReleaseActionV2Response,
  parseRoleSummaryFromPolicy,
  parseRuntimeView,
  parseSchemaGraphView,
  parseSchemaView,
  parseSelectConnectionV2Response,
  parseSessionTurnV2Response,
  parseSettingsView,
  parseSqlExplainV2Response,
} from "./mappers";

export interface TrsqlApiErrorOptions {
  readonly code?: string | null;
  readonly requestId?: string | null;
  readonly body?: unknown;
  readonly retryAfterSeconds?: number | null;
  readonly isUnknownOutcome?: boolean;
}

export class TrsqlApiError extends Error {
  readonly statusCode: number | null;
  readonly status: number | null;
  readonly detail: string;
  readonly code: string | null;
  readonly requestId: string | null;
  readonly body: unknown;
  readonly retryAfterSeconds: number | null;
  readonly isUnknownOutcome: boolean;

  constructor(
    message: string,
    statusCode: number | null,
    detail: string,
    options: TrsqlApiErrorOptions = {},
  ) {
    super(message);
    this.name = "TrsqlApiError";
    this.statusCode = statusCode;
    this.status = statusCode;
    this.detail = detail;
    this.code = options.code ?? null;
    this.requestId = options.requestId ?? null;
    this.body = options.body;
    this.retryAfterSeconds = options.retryAfterSeconds ?? null;
    this.isUnknownOutcome = options.isUnknownOutcome ?? false;
  }
}

export function normalizeBaseUrl(baseUrl: string): string {
  const trimmed = baseUrl.trim();
  if (!trimmed) {
    return "/api";
  }
  if (trimmed === "/") {
    return "";
  }
  return trimmed.endsWith("/") ? trimmed.slice(0, -1) : trimmed;
}

function parseRetryAfterHeader(response: Response): number | null {
  const raw = response.headers?.get?.("Retry-After") ?? null;
  if (!raw) {
    return null;
  }
  const parsed = Number.parseInt(raw.trim(), 10);
  if (!Number.isFinite(parsed) || parsed < 0) {
    return null;
  }
  return parsed;
}

interface ExtractedEnvelope {
  readonly detail: string;
  readonly code: string | null;
  readonly requestId: string | null;
  readonly retryAfterSeconds: number | null;
}

function extractErrorEnvelope(
  rawJson: unknown,
  response: Response,
): ExtractedEnvelope {
  const headerRetryAfter = parseRetryAfterHeader(response);
  let detail = response.statusText || `HTTP ${response.status}`;
  let code: string | null = null;
  let requestId: string | null = null;
  let bodyRetryAfter: number | null = null;

  if (isRecord(rawJson)) {
    if (typeof rawJson.detail === "string" && rawJson.detail.trim()) {
      detail = rawJson.detail.trim();
    } else if (typeof rawJson.message === "string" && rawJson.message.trim()) {
      detail = rawJson.message.trim();
    }
    if (typeof rawJson.reason_code === "string" && rawJson.reason_code.trim()) {
      code = rawJson.reason_code.trim();
    } else if (typeof rawJson.code === "string" && rawJson.code.trim()) {
      code = rawJson.code.trim();
    }
    if (typeof rawJson.request_id === "string" && rawJson.request_id.trim()) {
      requestId = rawJson.request_id.trim();
    } else if (
      typeof rawJson.requestId === "string" &&
      rawJson.requestId.trim()
    ) {
      requestId = rawJson.requestId.trim();
    }
    if (
      typeof rawJson.retry_after_seconds === "number" &&
      Number.isFinite(rawJson.retry_after_seconds) &&
      rawJson.retry_after_seconds >= 0
    ) {
      bodyRetryAfter = rawJson.retry_after_seconds;
    }
  }

  return {
    detail,
    code,
    requestId,
    retryAfterSeconds: headerRetryAfter ?? bodyRetryAfter,
  };
}

function mapStatusToError(
  status: number,
  envelope: ExtractedEnvelope,
  rawJson: unknown,
): TrsqlApiError {
  const opts: TrsqlApiErrorOptions = {
    code: envelope.code,
    requestId: envelope.requestId,
    body: rawJson,
    retryAfterSeconds: envelope.retryAfterSeconds,
    isUnknownOutcome: false,
  };

  switch (status) {
    case 401:
      return new TrsqlApiError(
        "Kimlik doğrulama başarısız (401). Lütfen geçerli bir Bearer Token girin.",
        401,
        envelope.detail,
        { ...opts, code: envelope.code ?? "UNAUTHORIZED" },
      );
    case 403:
      return new TrsqlApiError(
        envelope.detail && envelope.detail !== "Forbidden"
          ? `Erişim reddedildi (403): ${envelope.detail}`
          : "Bu işlem veya kaynak için yetkiniz yok (403).",
        403,
        envelope.detail,
        { ...opts, code: envelope.code ?? "FORBIDDEN" },
      );
    case 404:
      return new TrsqlApiError(
        "İstenen kaynak bulunamadı (404).",
        404,
        envelope.detail,
        { ...opts, code: envelope.code ?? "NOT_FOUND" },
      );
    case 409:
      return new TrsqlApiError(
        envelope.detail
          ? `Kapsam veya sürüm çakışması oluştu (409): ${envelope.detail}`
          : "Kapsam veya sürüm çakışması oluştu (409). Lütfen güncel durumu yenileyip yeniden doğrulayın.",
        409,
        envelope.detail,
        { ...opts, code: envelope.code ?? "CONFLICT" },
      );
    case 413:
      return new TrsqlApiError(
        envelope.detail
          ? `İstek boyutu izin verilen sınırı aşıyor (413): ${envelope.detail}`
          : "İstek boyutu izin verilen sınırı aşıyor (413).",
        413,
        envelope.detail,
        { ...opts, code: envelope.code ?? "PAYLOAD_TOO_LARGE" },
      );
    case 422:
      return new TrsqlApiError(
        envelope.detail
          ? `Sorgu isteği doğrulama kurallarına uymuyor (422): ${envelope.detail}`
          : "Sorgu isteği doğrulama kurallarına uymuyor (422).",
        422,
        envelope.detail,
        { ...opts, code: envelope.code ?? "VALIDATION_ERROR" },
      );
    case 429: {
      const retryNote =
        envelope.retryAfterSeconds !== null
          ? ` ${envelope.retryAfterSeconds} saniye sonra tekrar deneyin.`
          : " Lütfen daha sonra tekrar deneyin.";
      return new TrsqlApiError(
        `İstek hız sınırı aşıldı (429).${retryNote}`,
        429,
        envelope.detail,
        { ...opts, code: envelope.code ?? "RATE_LIMITED" },
      );
    }
    case 503:
      return new TrsqlApiError(
        envelope.detail
          ? `Servis geçici olarak hazır değil veya erişilemiyor (503): ${envelope.detail}`
          : "Servis geçici olarak hazır değil veya erişilemiyor (503).",
        503,
        envelope.detail,
        { ...opts, code: envelope.code ?? "SERVICE_UNAVAILABLE" },
      );
    default:
      return new TrsqlApiError(
        `Sunucu isteği işleyemedi (${status}).`,
        status,
        envelope.detail,
        opts,
      );
  }
}

interface RequestOptions<TResponse> {
  readonly baseUrl: string;
  readonly endpoint: string;
  readonly method: "GET" | "POST" | "PUT" | "DELETE";
  readonly token?: string;
  readonly body?: unknown;
  readonly signal?: AbortSignal;
  readonly validator: (raw: unknown) => TResponse;
  readonly isMutation?: boolean;
  readonly networkErrorMessage?: string;
  readonly map503Body?: (raw: unknown) => unknown;
}

async function requestJson<TResponse>(
  options: RequestOptions<TResponse>,
): Promise<TResponse> {
  const url = `${normalizeBaseUrl(options.baseUrl)}${options.endpoint}`;
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const trimmedToken = options.token?.trim() ?? "";
  if (trimmedToken) {
    headers.Authorization = `Bearer ${trimmedToken}`;
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method: options.method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    if (options.isMutation) {
      throw new TrsqlApiError(
        "Sunucu bağlantısı işlem sırasında kesildi; işlemin sunucuda tamamlanıp tamamlanmadığı bilinmiyor (tekrar gönderilmedi). Lütfen durumu yenileyerek doğrulayın.",
        null,
        err instanceof Error ? err.message : "Bağlantı kesildi",
        {
          code: "UNKNOWN_MUTATION_OUTCOME",
          isUnknownOutcome: true,
        },
      );
    }
    throw new TrsqlApiError(
      options.networkErrorMessage ??
        "API sunucusuna ulaşılamadı. Yerel bağlantıyı kontrol edin.",
      null,
      err instanceof Error ? err.message : "Bağlantı kurulamadı",
      {
        code: "NETWORK_ERROR",
        isUnknownOutcome: false,
      },
    );
  }

  let rawJson: unknown = undefined;
  try {
    rawJson = await response.json();
  } catch {
    rawJson = undefined;
  }

  if (!response.ok) {
    const envelope = extractErrorEnvelope(rawJson, response);
    let mappedBody: unknown = rawJson;
    if (response.status === 503 && options.map503Body && rawJson !== undefined) {
      try {
        mappedBody = options.map503Body(rawJson);
      } catch {
        mappedBody = rawJson;
      }
    }
    throw mapStatusToError(response.status, envelope, mappedBody);
  }

  try {
    return options.validator(rawJson);
  } catch (valErr) {
    const reqId = isRecord(rawJson) && typeof rawJson.request_id === "string"
      ? rawJson.request_id
      : null;
    throw new TrsqlApiError(
      "Sunucu yanıtı beklenen veri sözleşmesiyle eşleşmiyor.",
      response.status,
      valErr instanceof Error ? valErr.message : "Geçersiz yanıt biçimi",
      {
        code: "INVALID_RESPONSE_SHAPE",
        requestId: reqId,
        body: rawJson,
      },
    );
  }
}

/* ============================================================================
 * Core & V1 Health / Readiness / Query Endpoints
 * ========================================================================== */

export async function fetchHealth(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<HealthResponse> {
  return requestJson({
    baseUrl,
    endpoint: "/health",
    method: "GET",
    signal,
    validator: parseHealthResponse,
    networkErrorMessage:
      "API sağlık kontrolüne erişilemedi. Sunucu adresini ve yerel bağlantıyı kontrol edin.",
  });
}

export async function fetchLive(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<HealthResponse> {
  return requestJson({
    baseUrl,
    endpoint: "/live",
    method: "GET",
    signal,
    validator: parseHealthResponse,
  });
}

export async function fetchReady(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<ReadinessResponse> {
  return requestJson({
    baseUrl,
    endpoint: "/ready",
    method: "GET",
    signal,
    validator: parseReadinessResponse,
    map503Body: parseReadinessResponse,
  });
}

export async function fetchReadyWithStatus(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<{ readonly httpStatus: number; readonly readiness: ReadinessResponse }> {
  try {
    const readiness = await fetchReady(baseUrl, signal);
    return { httpStatus: 200, readiness };
  } catch (err) {
    if (err instanceof TrsqlApiError && err.statusCode === 503) {
      const parsed = extractReadinessFromError(err);
      if (parsed) {
        return { httpStatus: 503, readiness: parsed };
      }
    }
    throw err;
  }
}

export function extractReadinessFromError(
  err: unknown,
): ReadinessResponse | null {
  if (!(err instanceof TrsqlApiError) || err.statusCode !== 503) {
    return null;
  }
  try {
    return parseReadinessResponse(err.body);
  } catch {
    return null;
  }
}

export async function fetchReadyDetails(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<HealthView> {
  return requestJson({
    baseUrl,
    endpoint: "/ready/details",
    method: "GET",
    token,
    signal,
    validator: parseHealthView,
    map503Body: parseHealthView,
  });
}

export function extractHealthViewFromError(err: unknown): HealthView | null {
  if (!(err instanceof TrsqlApiError) || err.statusCode !== 503) {
    return null;
  }
  try {
    return parseHealthView(err.body);
  } catch {
    return null;
  }
}

export async function fetchLegacyMetrics(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<MetricsSnapshotView> {
  return requestJson({
    baseUrl,
    endpoint: "/metrics",
    method: "GET",
    token,
    signal,
    validator: parseMetricsSnapshotView,
  });
}

export async function previewPlan(
  baseUrl: string,
  token: string,
  body: QueryBody,
  signal?: AbortSignal,
): Promise<PlanPreview> {
  const payload: Record<string, unknown> = {
    question: body.question,
    connection_id: body.connection_id,
  };
  if (body.session_id !== undefined && body.session_id !== null) {
    payload.session_id = body.session_id;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v1/plan",
    method: "POST",
    token,
    body: payload,
    signal,
    validator: parsePlanPreview,
    networkErrorMessage:
      "Plan önizlemesi alınamadı. TRSQL API sunucusunun çalıştığından emin olun.",
  });
}

export async function submitQuery(
  baseUrl: string,
  token: string,
  body: QueryBody,
  signal?: AbortSignal,
): Promise<PipelineOutcome> {
  const payload: Record<string, unknown> = {
    question: body.question,
    connection_id: body.connection_id,
  };
  if (body.session_id !== undefined && body.session_id !== null) {
    payload.session_id = body.session_id;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v1/query",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parsePipelineOutcome,
    networkErrorMessage:
      "TRSQL API sunucusuna ulaşılamadı. Servisin çalıştığından emin olun.",
  });
}

export async function commitPlanV1(
  baseUrl: string,
  token: string,
  body: PlanCommitV1Request,
  signal?: AbortSignal,
): Promise<PlanCommitV1Response> {
  return requestJson({
    baseUrl,
    endpoint: "/v1/plan/commit",
    method: "POST",
    token,
    body: {
      connection_id: body.connectionId,
      scope_hash: body.scopeHash,
      dialect: body.dialect,
      sql: body.sql,
    },
    signal,
    isMutation: true,
    validator: parsePlanCommitV1Response,
  });
}

export async function submitApprovedQueryV1(
  baseUrl: string,
  token: string,
  body: ApprovedQueryV1Request,
  signal?: AbortSignal,
): Promise<PipelineOutcome> {
  const payload: Record<string, unknown> = {
    token_id: body.tokenId,
    question: body.question,
    connection_id: body.connectionId,
    scope_hash: body.scopeHash,
  };
  if (body.expectedSql !== undefined) {
    payload.expected_sql = body.expectedSql;
  }
  if (body.sessionId !== undefined && body.sessionId !== null) {
    payload.session_id = body.sessionId;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v1/query/approved",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parsePipelineOutcome,
  });
}

/* ============================================================================
 * V2 Auth & HITL Exact-Execution Endpoints
 * ========================================================================== */

export async function fetchAuthMe(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<AuthIdentity> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/auth/me",
    method: "GET",
    token,
    signal,
    validator: parseAuthIdentity,
  });
}

export async function createPlanV2(
  baseUrl: string,
  token: string,
  body: CreatePlanV2Request,
  signal?: AbortSignal,
): Promise<PlanV2Preview> {
  const payload: Record<string, unknown> = {
    question: body.question,
    connection_id: body.connectionId,
  };
  if (body.sessionId !== undefined && body.sessionId !== null) {
    payload.session_id = body.sessionId;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/plans",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parsePlanV2Preview,
  });
}

export async function approvePlanV2(
  baseUrl: string,
  token: string,
  planId: string,
  body: ApprovePlanV2Request,
  signal?: AbortSignal,
): Promise<ApprovalTokenV2> {
  const payload: Record<string, unknown> = {
    expected_version: body.expectedVersion,
    expected_plan_hash: body.expectedPlanHash,
    expected_scope_hash: body.expectedScopeHash,
  };
  if (body.confirmedTables !== undefined) {
    payload.confirmed_tables = body.confirmedTables;
  }
  return requestJson({
    baseUrl,
    endpoint: `/v2/plans/${encodeURIComponent(planId)}/approve`,
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parseApprovalTokenV2,
  });
}

export async function executePlanV2(
  baseUrl: string,
  token: string,
  planId: string,
  body: ExecutePlanV2Request,
  signal?: AbortSignal,
): Promise<PipelineOutcome> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/plans/${encodeURIComponent(planId)}/execute`,
    method: "POST",
    token,
    body: {
      approval_token: body.approvalToken,
    },
    signal,
    isMutation: true,
    validator: parsePipelineOutcome,
  });
}

export async function submitSessionTurnV2(
  baseUrl: string,
  token: string,
  sessionId: string,
  body: SessionTurnV2Request,
  signal?: AbortSignal,
): Promise<SessionTurnV2Response> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/sessions/${encodeURIComponent(sessionId)}/turns`,
    method: "POST",
    token,
    body: {
      question: body.question,
      connection_id: body.connectionId,
      expected_revision: body.expectedRevision,
    },
    signal,
    isMutation: true,
    validator: parseSessionTurnV2Response,
  });
}

/* ============================================================================
 * V2 Connections & Scoped Schema / Graph Endpoints
 * ========================================================================== */

export async function fetchConnectionsV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<ConnectionView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/connections",
    method: "GET",
    token,
    signal,
    validator: parseConnectionView,
  });
}

export async function createConnectionV2(
  baseUrl: string,
  token: string,
  body: CreateConnectionV2Request,
  signal?: AbortSignal,
): Promise<ConnectionListItem> {
  const payload: Record<string, unknown> = {
    connection_id: body.connectionId,
    dialect: body.dialect,
    secret_ref: body.secretRef,
  };
  if (body.allowedSchemas !== undefined) {
    payload.allowed_schemas = body.allowedSchemas;
  }
  if (body.enabled !== undefined) {
    payload.enabled = body.enabled;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/connections",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: (raw) => parseConnectionItemFromCreate(raw, body.connectionId),
  });
}

export async function selectConnectionV2(
  baseUrl: string,
  token: string,
  connectionId: string,
  signal?: AbortSignal,
): Promise<SelectConnectionV2Response> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/connections/${encodeURIComponent(connectionId)}/select`,
    method: "POST",
    token,
    signal,
    isMutation: true,
    validator: parseSelectConnectionV2Response,
  });
}

export async function fetchSchemaV2(
  baseUrl: string,
  token: string,
  connectionId: string,
  signal?: AbortSignal,
): Promise<SchemaView> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/connections/${encodeURIComponent(connectionId)}/schema`,
    method: "GET",
    token,
    signal,
    validator: parseSchemaView,
  });
}

export async function fetchSchemaGraphV2(
  baseUrl: string,
  token: string,
  connectionId: string,
  signal?: AbortSignal,
): Promise<SchemaGraphView> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/connections/${encodeURIComponent(connectionId)}/schema/graph`,
    method: "GET",
    token,
    signal,
    validator: parseSchemaGraphView,
  });
}

/* ============================================================================
 * V2 SQL, Knowledge & Metrics Catalog Endpoints
 * ========================================================================== */

export async function explainSqlV2(
  baseUrl: string,
  token: string,
  body: SqlExplainV2Request,
  signal?: AbortSignal,
): Promise<SqlExplainV2Response> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/sql/explain",
    method: "POST",
    token,
    body: {
      connection_id: body.connectionId,
      sql: body.sql,
    },
    signal,
    validator: parseSqlExplainV2Response,
  });
}

export async function validateSqlV2(
  baseUrl: string,
  token: string,
  body: SqlValidateV2Request,
  signal?: AbortSignal,
): Promise<PlanV2Preview> {
  const payload: Record<string, unknown> = {
    connection_id: body.connectionId,
    sql: body.sql,
  };
  if (body.basePlanId !== undefined && body.basePlanId !== null) {
    payload.base_plan_id = body.basePlanId;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/sql/validate",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parsePlanV2Preview,
  });
}

export async function fetchKnowledgeV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<KnowledgeView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/knowledge",
    method: "GET",
    token,
    signal,
    validator: parseKnowledgeView,
  });
}

export async function transitionKnowledgeV2(
  baseUrl: string,
  token: string,
  docId: string,
  body: KnowledgeTransitionV2Request,
  signal?: AbortSignal,
): Promise<KnowledgeDocItem> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/knowledge/${encodeURIComponent(docId)}/transition`,
    method: "POST",
    token,
    body: {
      action: body.action,
      expected_version: body.expectedVersion,
    },
    signal,
    isMutation: true,
    validator: (raw) => parseKnowledgeDocFromTransition(raw, docId),
  });
}

export async function fetchMetricsCatalogV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<MetricView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/metrics-catalog",
    method: "GET",
    token,
    signal,
    validator: parseMetricView,
  });
}

export async function activateMetricV2(
  baseUrl: string,
  token: string,
  metricId: string,
  body: MetricActivateV2Request,
  signal?: AbortSignal,
): Promise<MetricItemView> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/metrics-catalog/${encodeURIComponent(metricId)}/activate`,
    method: "POST",
    token,
    body: {
      expected_version: body.expectedVersion,
    },
    signal,
    isMutation: true,
    validator: (raw) => parseMetricItemFromActivation(raw, metricId),
  });
}

/* ============================================================================
 * V2 Runtime, Security Policy, Benchmark & Compare Endpoints
 * ========================================================================== */

export async function fetchRuntimeV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<RuntimeView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/runtime",
    method: "GET",
    token,
    signal,
    validator: parseRuntimeView,
  });
}

export async function swapRuntimeProfileV2(
  baseUrl: string,
  token: string,
  body: RuntimeSwapV2Request,
  signal?: AbortSignal,
): Promise<RuntimeView> {
  const payload: Record<string, unknown> = {
    target_profile_id: body.targetProfileId,
    profile_id: body.targetProfileId,
  };
  if (body.expectedLeaseId !== undefined && body.expectedLeaseId !== null) {
    payload.expected_lease_id = body.expectedLeaseId;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/runtime/swap",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parseRuntimeView,
  });
}

export async function fetchSecurityPoliciesV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<PolicyView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/security/policies",
    method: "GET",
    token,
    signal,
    validator: parsePolicyView,
  });
}

export async function updateRoleMaxRowsV2(
  baseUrl: string,
  token: string,
  role: string,
  body: UpdateRoleMaxRowsV2Request,
  signal?: AbortSignal,
): Promise<RoleScopeSummary> {
  const payload: Record<string, unknown> = {
    max_rows: body.maxRows,
  };
  if (
    body.expectedPolicyRevision !== undefined &&
    body.expectedPolicyRevision !== null
  ) {
    const revStr = String(body.expectedPolicyRevision).trim();
    if (/^\d+$/.test(revStr)) {
      payload.expected_revision = Number.parseInt(revStr, 10);
    } else {
      payload.expected_policy_revision = revStr;
      payload.expected_revision = revStr;
    }
  }
  return requestJson({
    baseUrl,
    endpoint: `/v2/security/roles/${encodeURIComponent(role)}/max-rows`,
    method: "PUT",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: (raw) => parseRoleSummaryFromPolicy(raw, role),
  });
}

export async function fetchBenchmarksV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<ExperimentView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/benchmarks",
    method: "GET",
    token,
    signal,
    validator: parseExperimentView,
  });
}

export async function launchBenchmarkV2(
  baseUrl: string,
  token: string,
  body: LaunchBenchmarkV2Request,
  signal?: AbortSignal,
): Promise<BenchmarkRunRecord> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/benchmarks",
    method: "POST",
    token,
    body: {
      dataset_id: body.datasetId,
      profile_id: body.profileId,
      mode: body.mode,
    },
    signal,
    isMutation: true,
    validator: (raw) =>
      parseBenchmarkRunFromLaunch(raw, body.datasetId, body.profileId),
  });
}

export async function cancelBenchmarkV2(
  baseUrl: string,
  token: string,
  runId: string,
  signal?: AbortSignal,
): Promise<CancelBenchmarkV2Response> {
  return requestJson({
    baseUrl,
    endpoint: `/v2/benchmarks/${encodeURIComponent(runId)}/cancel`,
    method: "POST",
    token,
    signal,
    isMutation: true,
    validator: (raw) => parseCancelBenchmarkV2Response(raw, runId),
  });
}

export async function fetchComparisonV2(
  baseUrl: string,
  token: string,
  params?: { readonly baselineId?: string; readonly candidateId?: string },
  signal?: AbortSignal,
): Promise<ComparisonView> {
  const qs = new URLSearchParams();
  if (params?.baselineId) {
    qs.set("baseline_id", params.baselineId);
  }
  if (params?.candidateId) {
    qs.set("candidate_id", params.candidateId);
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return requestJson({
    baseUrl,
    endpoint: `/v2/experiments/compare${suffix}`,
    method: "GET",
    token,
    signal,
    validator: parseComparisonView,
  });
}

/* ============================================================================
 * V2 Audit, Metrics, Dashboard, Exports, History & Release Endpoints
 * ========================================================================== */

export async function fetchAuditV2(
  baseUrl: string,
  token: string,
  filters?: AuditFilterParams,
  signal?: AbortSignal,
): Promise<AuditView> {
  const qs = new URLSearchParams();
  if (filters?.stage) {
    qs.set("stage", filters.stage);
  }
  if (filters?.limit !== undefined) {
    qs.set("limit", String(filters.limit));
  }
  if (filters?.offset !== undefined) {
    qs.set("offset", String(filters.offset));
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return requestJson({
    baseUrl,
    endpoint: `/v2/audit${suffix}`,
    method: "GET",
    token,
    signal,
    validator: parseAuditView,
  });
}

export async function fetchMetricsV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<MetricsSnapshotView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/metrics",
    method: "GET",
    token,
    signal,
    validator: parseMetricsSnapshotView,
  });
}

export async function fetchDashboardV2(
  baseUrl: string,
  token: string,
  dashboardId?: string,
  signal?: AbortSignal,
): Promise<DashboardView> {
  const qs = dashboardId
    ? `?dashboard_id=${encodeURIComponent(dashboardId)}`
    : "";
  return requestJson({
    baseUrl,
    endpoint: `/v2/dashboard${qs}`,
    method: "GET",
    token,
    signal,
    validator: parseDashboardView,
  });
}

export async function drilldownDashboardV2(
  baseUrl: string,
  token: string,
  body: DashboardDrilldownV2Request,
  signal?: AbortSignal,
): Promise<PlanV2Preview> {
  const payload: Record<string, unknown> = {
    dashboard_id: body.dashboardId,
    widget_id: body.widgetId,
    level: body.level,
  };
  if (body.filterValue !== undefined && body.filterValue !== null) {
    payload.filter_value = body.filterValue;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/dashboard/drilldown",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parsePlanV2Preview,
  });
}

export async function createExportV2(
  baseUrl: string,
  token: string,
  body: CreateExportV2Request,
  signal?: AbortSignal,
): Promise<ExportArtifact> {
  const payload: Record<string, unknown> = {
    report_ref: body.reportRef,
    format: body.format,
  };
  if (
    body.expectedPolicyHash !== undefined &&
    body.expectedPolicyHash !== null
  ) {
    payload.expected_policy_hash = body.expectedPolicyHash;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/exports",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parseExportArtifact,
  });
}

export async function fetchHistoryV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<HistoryView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/history",
    method: "GET",
    token,
    signal,
    validator: parseHistoryView,
  });
}

export async function clearHistoryV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<HistoryClearV2Response> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/history",
    method: "DELETE",
    token,
    signal,
    isMutation: true,
    validator: parseHistoryClearV2Response,
  });
}

export async function fetchReleaseSettingsV2(
  baseUrl: string,
  token: string,
  signal?: AbortSignal,
): Promise<SettingsView> {
  return requestJson({
    baseUrl,
    endpoint: "/v2/settings/release",
    method: "GET",
    token,
    signal,
    validator: parseSettingsView,
  });
}

export async function approveReleaseV2(
  baseUrl: string,
  token: string,
  body: ReleaseActionV2Request,
  signal?: AbortSignal,
): Promise<ReleaseActionV2Response> {
  const payload: Record<string, unknown> = {};
  if (body.releaseId !== undefined && body.releaseId !== null) {
    payload.release_id = body.releaseId;
  }
  if (body.reason !== undefined && body.reason !== null) {
    payload.reason = body.reason;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/settings/release/approve",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parseReleaseActionV2Response,
  });
}

export async function rollbackReleaseV2(
  baseUrl: string,
  token: string,
  body: ReleaseActionV2Request,
  signal?: AbortSignal,
): Promise<ReleaseActionV2Response> {
  const payload: Record<string, unknown> = {};
  if (body.rollbackTag !== undefined && body.rollbackTag !== null) {
    payload.rollback_tag = body.rollbackTag;
  }
  if (body.reason !== undefined && body.reason !== null) {
    payload.reason = body.reason;
  }
  return requestJson({
    baseUrl,
    endpoint: "/v2/settings/release/rollback",
    method: "POST",
    token,
    body: payload,
    signal,
    isMutation: true,
    validator: parseReleaseActionV2Response,
  });
}
