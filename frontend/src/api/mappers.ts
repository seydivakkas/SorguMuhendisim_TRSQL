import {
  OutcomeStatus,
  type ApprovalTokenV2,
  type AuditTimelineEvent,
  type AuditView,
  type AuthIdentity,
  type BenchmarkDatasetOption,
  type BenchmarkJobStatus,
  type BenchmarkRunMode,
  type BenchmarkRunRecord,
  type BenchmarkSplitRole,
  type CancelBenchmarkV2Response,
  type CellValue,
  type ChartKind,
  type ChartSpec,
  type ComparisonRunCard,
  type ComparisonView,
  type ComponentHealth,
  type ComponentStatus,
  type ConnectionListItem,
  type ConnectionView,
  type DashboardKpiItem,
  type DashboardView,
  type DashboardWidgetCard,
  type ExperimentView,
  type ExportArtifact,
  type GovernanceStatus,
  type HealthResponse,
  type HealthView,
  type HistoryClearV2Response,
  type HistoryView,
  type JoinStep,
  type KnowledgeDocItem,
  type KnowledgeView,
  type MetricItemView,
  type MetricsSnapshotView,
  type MetricView,
  type PairedScenarioPreview,
  type PipelineOutcome,
  type PlanCommitV1Response,
  type PlanPreview,
  type PlanV2Preview,
  type PlanV2PreviewDetails,
  type PolicyView,
  type ReadinessResponse,
  type RelationCardinality,
  type ReleaseActionV2Response,
  type ResultReport,
  type RoleScopeSummary,
  type RuntimeLeaseInfo,
  type RuntimeProfileOption,
  type RuntimeView,
  type SchemaExplorerEntry,
  type SchemaGraphColumn,
  type SchemaGraphEdge,
  type SchemaGraphNode,
  type SchemaGraphView,
  type SchemaView,
  type ScopedHistoryItem,
  type SelectConnectionV2Response,
  type SessionTurnV2Response,
  type SettingsView,
  type SqlExplainV2Response,
} from "../types/contracts";

type JsonRecord = Record<string, unknown>;

export function isRecord(value: unknown): value is JsonRecord {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function assertRecord(value: unknown, label: string): JsonRecord {
  if (!isRecord(value)) {
    throw new Error(`${label} bir JSON nesnesi olmalıdır.`);
  }
  return value;
}

function getField(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): unknown {
  if (Object.prototype.hasOwnProperty.call(obj, snakeKey)) {
    return obj[snakeKey];
  }
  if (camelKey && Object.prototype.hasOwnProperty.call(obj, camelKey)) {
    return obj[camelKey];
  }
  return undefined;
}

function readString(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
  allowEmpty = true,
): string {
  const val = getField(obj, snakeKey, camelKey);
  if (typeof val !== "string") {
    throw new Error(`${snakeKey} alanı metin olmalıdır.`);
  }
  if (!allowEmpty && !val.trim()) {
    throw new Error(`${snakeKey} alanı boş olamaz.`);
  }
  return val;
}

function readNullableString(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): string | null {
  const val = getField(obj, snakeKey, camelKey);
  if (val === undefined || val === null) {
    return null;
  }
  if (typeof val !== "string") {
    throw new Error(`${snakeKey} alanı metin veya null olmalıdır.`);
  }
  return val;
}

function readOptionalString(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): string | undefined {
  const val = getField(obj, snakeKey, camelKey);
  if (val === undefined || val === null) {
    return undefined;
  }
  if (typeof val !== "string") {
    throw new Error(`${snakeKey} alanı metin olmalıdır.`);
  }
  return val;
}

function readFiniteNumber(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): number {
  const val = getField(obj, snakeKey, camelKey);
  if (typeof val !== "number" || !Number.isFinite(val)) {
    throw new Error(`${snakeKey} alanı sonlu bir sayı olmalıdır.`);
  }
  return val;
}

function readNullableFiniteNumber(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): number | null {
  const val = getField(obj, snakeKey, camelKey);
  if (val === undefined || val === null) {
    return null;
  }
  if (typeof val !== "number" || !Number.isFinite(val)) {
    throw new Error(`${snakeKey} alanı sonlu bir sayı veya null olmalıdır.`);
  }
  return val;
}

function readBoolean(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): boolean {
  const val = getField(obj, snakeKey, camelKey);
  if (typeof val !== "boolean") {
    throw new Error(`${snakeKey} alanı boolean olmalıdır.`);
  }
  return val;
}

function readNullableBoolean(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): boolean | null {
  const val = getField(obj, snakeKey, camelKey);
  if (val === undefined || val === null) {
    return null;
  }
  if (typeof val !== "boolean") {
    throw new Error(`${snakeKey} alanı boolean veya null olmalıdır.`);
  }
  return val;
}

function readOptionalBoolean(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): boolean | undefined {
  const val = getField(obj, snakeKey, camelKey);
  if (val === undefined || val === null) {
    return undefined;
  }
  if (typeof val !== "boolean") {
    throw new Error(`${snakeKey} alanı boolean olmalıdır.`);
  }
  return val;
}

function readArray(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): readonly unknown[] {
  const val = getField(obj, snakeKey, camelKey);
  if (!Array.isArray(val)) {
    throw new Error(`${snakeKey} alanı dizi olmalıdır.`);
  }
  return val;
}

function readStringArray(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
  optionalDefaultEmpty = false,
): readonly string[] {
  const raw = getField(obj, snakeKey, camelKey);
  if (raw === undefined && optionalDefaultEmpty) {
    return [];
  }
  if (!Array.isArray(raw)) {
    throw new Error(`${snakeKey} alanı metin dizisi olmalıdır.`);
  }
  return raw.map((item, idx) => {
    if (typeof item !== "string") {
      throw new Error(`${snakeKey}[${idx}] metin olmalıdır.`);
    }
    return item;
  });
}

function readNumberArray(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): readonly number[] {
  const raw = readArray(obj, snakeKey, camelKey);
  return raw.map((item, idx) => {
    if (typeof item !== "number" || !Number.isFinite(item)) {
      throw new Error(`${snakeKey}[${idx}] sonlu bir sayı olmalıdır.`);
    }
    return item;
  });
}

function readEnum<T extends string>(
  value: unknown,
  allowed: readonly T[],
  label: string,
): T {
  if (typeof value !== "string" || !allowed.includes(value as T)) {
    throw new Error(`${label} geçersiz enum değeri: ${String(value)}`);
  }
  return value as T;
}

function readRecordOfNumbers(
  obj: JsonRecord,
  snakeKey: string,
  camelKey?: string,
): Readonly<Record<string, number>> {
  const raw = getField(obj, snakeKey, camelKey);
  if (raw === undefined || raw === null) {
    return {};
  }
  const rec = assertRecord(raw, snakeKey);
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(rec)) {
    if (typeof v !== "number" || !Number.isFinite(v)) {
      throw new Error(`${snakeKey}.${k} sonlu bir sayı olmalıdır.`);
    }
    out[k] = v;
  }
  return out;
}

const OUTCOME_STATUSES: readonly OutcomeStatus[] = [
  OutcomeStatus.ANSWERED,
  OutcomeStatus.NEEDS_CLARIFICATION,
  OutcomeStatus.REJECTED,
  OutcomeStatus.RETRY_BUDGET_EXHAUSTED,
  OutcomeStatus.ERROR,
];

const CHART_KINDS: readonly ChartKind[] = ["bar", "line", "pie", "table"];
const COMPONENT_STATUSES: readonly ComponentStatus[] = [
  "ok",
  "degraded",
  "unavailable",
];
const GOVERNANCE_STATUSES: readonly GovernanceStatus[] = [
  "draft",
  "review",
  "approved",
  "retired",
];
const CARDINALITIES: readonly RelationCardinality[] = [
  "1:1",
  "N:1",
  "1:N",
  "unknown",
];
const SPLIT_ROLES: readonly BenchmarkSplitRole[] = [
  "dev",
  "calibration",
  "holdout",
];
const BENCHMARK_MODES: readonly BenchmarkRunMode[] = [
  "synthetic_dry_run",
  "real_gpu_eval",
];
const BENCHMARK_JOB_STATUSES: readonly BenchmarkJobStatus[] = [
  "queued",
  "running",
  "completed",
  "failed",
  "canceled",
  "cancelled",
];

function parseCellValue(raw: unknown, rowIdx: number, colIdx: number): CellValue {
  if (
    raw === null ||
    typeof raw === "string" ||
    typeof raw === "boolean"
  ) {
    return raw;
  }
  if (typeof raw === "number") {
    if (!Number.isFinite(raw)) {
      throw new Error(`rows[${rowIdx}][${colIdx}] sonlu olmayan sayı içeriyor.`);
    }
    return raw;
  }
  throw new Error(
    `rows[${rowIdx}][${colIdx}] yalnızca ilkel hücre değeri (string|number|boolean|null) olabilir.`,
  );
}

function parseChartSpec(raw: unknown): ChartSpec {
  const rec = assertRecord(raw, "chart");
  const kind = readEnum(rec.kind, CHART_KINDS, "chart.kind");
  const x = readNullableString(rec, "x");
  const y = readNullableString(rec, "y");
  return { kind, x, y };
}

export function parseResultReport(raw: unknown): ResultReport {
  const rec = assertRecord(raw, "report");
  const title = readString(rec, "title");
  const summary = readString(rec, "summary");
  const columns = readStringArray(rec, "columns");
  const rawRows = readArray(rec, "rows");
  const rows: (readonly CellValue[])[] = rawRows.map((rowVal, rIdx) => {
    if (!Array.isArray(rowVal)) {
      throw new Error(`rows[${rIdx}] dizi olmalıdır.`);
    }
    if (rowVal.length !== columns.length) {
      throw new Error(
        `rows[${rIdx}] sütun sayısıyla eşleşmiyor (${rowVal.length} != ${columns.length}).`,
      );
    }
    return rowVal.map((cell, cIdx) => parseCellValue(cell, rIdx, cIdx));
  });
  const chart = parseChartSpec(rec.chart);
  const sql = readString(rec, "sql");
  const metrics_used = readStringArray(rec, "metrics_used", "metricsUsed");
  const truncated = readBoolean(rec, "truncated");
  return {
    title,
    summary,
    columns,
    rows,
    chart,
    sql,
    metrics_used,
    truncated,
  };
}

function parseJoinStep(raw: unknown, idx: number): JoinStep {
  const rec = assertRecord(raw, `join_path[${idx}]`);
  const fromTable =
    getField(rec, "from_table", "fromTable") !== undefined
      ? readString(rec, "from_table", "fromTable", false)
      : readString(rec, "left_table", "leftTable", false);
  const fromColumn =
    getField(rec, "from_column", "fromColumn") !== undefined
      ? readString(rec, "from_column", "fromColumn", false)
      : readString(rec, "left_column", "leftColumn", false);
  const toTable =
    getField(rec, "to_table", "toTable") !== undefined
      ? readString(rec, "to_table", "toTable", false)
      : readString(rec, "right_table", "rightTable", false);
  const toColumn =
    getField(rec, "to_column", "toColumn") !== undefined
      ? readString(rec, "to_column", "toColumn", false)
      : readString(rec, "right_column", "rightColumn", false);
  return {
    from_table: fromTable,
    from_column: fromColumn,
    to_table: toTable,
    to_column: toColumn,
  };
}

export function parseHealthResponse(raw: unknown): HealthResponse {
  const rec = assertRecord(raw, "HealthResponse");
  return {
    status: readString(rec, "status", undefined, false),
  };
}

export function parseReadinessResponse(raw: unknown): ReadinessResponse {
  const rec = assertRecord(raw, "ReadinessResponse");
  const status = readEnum(rec.status, ["ready", "not_ready"] as const, "status");
  const ready = readBoolean(rec, "ready");
  return { status, ready };
}

function parseComponentHealth(raw: unknown, idx: number): ComponentHealth {
  const rec = assertRecord(raw, `components[${idx}]`);
  return {
    name: readString(rec, "name", undefined, false),
    status: readEnum(rec.status, COMPONENT_STATUSES, `components[${idx}].status`),
    message:
      getField(rec, "message") === undefined
        ? ""
        : readString(rec, "message"),
  };
}

export function parseHealthView(raw: unknown): HealthView {
  const rec = assertRecord(raw, "HealthView");
  const statusRaw = getField(rec, "status");
  const status =
    statusRaw === undefined || statusRaw === null
      ? null
      : readEnum(statusRaw, COMPONENT_STATUSES, "status");
  const ready = readNullableBoolean(rec, "ready");
  const rawComponents = getField(rec, "components");
  const components =
    rawComponents === undefined
      ? []
      : readArray(rec, "components").map((item, idx) =>
          parseComponentHealth(item, idx),
        );
  const queueDepth = readNullableFiniteNumber(rec, "queue_depth", "queueDepth");
  const activeModelProfile = readNullableString(
    rec,
    "active_model_profile",
    "activeModelProfile",
  );
  const dbStatusRaw = getField(rec, "database_status", "databaseStatus");
  const databaseStatus =
    dbStatusRaw === undefined || dbStatusRaw === null
      ? null
      : readEnum(dbStatusRaw, COMPONENT_STATUSES, "database_status");
  const checkedAt = readNullableString(rec, "checked_at", "checkedAt");
  const isSyntheticFixture = readOptionalBoolean(
    rec,
    "is_synthetic_fixture",
    "isSyntheticFixture",
  );
  return {
    status,
    ready,
    components,
    queueDepth,
    activeModelProfile,
    databaseStatus,
    checkedAt,
    isSyntheticFixture,
  };
}

export function parseAuthIdentity(raw: unknown): AuthIdentity {
  const rec = assertRecord(raw, "AuthIdentity");
  return {
    actorId: readString(rec, "actor_id", "actorId", false),
    tenantId: readString(rec, "tenant_id", "tenantId", false),
    roles: readStringArray(rec, "roles"),
    capabilities: readStringArray(rec, "capabilities"),
    policyRevision: readString(rec, "policy_revision", "policyRevision"),
    sessionExpiresAt: readNullableString(
      rec,
      "session_expires_at",
      "sessionExpiresAt",
    ),
  };
}

export function parsePlanPreview(raw: unknown): PlanPreview {
  const rec = assertRecord(raw, "PlanPreview");
  const rawJoinPath = readArray(rec, "join_path", "joinPath");
  return {
    request_id: readString(rec, "request_id", "requestId", false),
    status: readEnum(rec.status, OUTCOME_STATUSES, "PlanPreview.status"),
    intent: readString(rec, "intent"),
    tables: readStringArray(rec, "tables"),
    columns: readStringArray(rec, "columns"),
    join_path: rawJoinPath.map((step, idx) => parseJoinStep(step, idx)),
    metrics: readStringArray(rec, "metrics"),
    rules: readStringArray(rec, "rules"),
    clarification: readNullableString(rec, "clarification"),
    template_matched: readNullableString(
      rec,
      "template_matched",
      "templateMatched",
    ),
  };
}

export function parsePipelineOutcome(raw: unknown): PipelineOutcome {
  const rec = assertRecord(raw, "PipelineOutcome");
  const rawReport = getField(rec, "report");
  return {
    request_id: readString(rec, "request_id", "requestId", false),
    status: readEnum(rec.status, OUTCOME_STATUSES, "PipelineOutcome.status"),
    attempts: readFiniteNumber(rec, "attempts"),
    report:
      rawReport === undefined || rawReport === null
        ? null
        : parseResultReport(rawReport),
    clarification: readNullableString(rec, "clarification"),
    reason: readNullableString(rec, "reason"),
  };
}

export function parsePlanCommitV1Response(raw: unknown): PlanCommitV1Response {
  const rec = assertRecord(raw, "PlanCommitV1Response");
  return {
    tokenId: readString(rec, "token_id", "tokenId", false),
    sqlSha256: readString(rec, "sql_sha256", "sqlSha256", false),
    scopeHash: readString(rec, "scope_hash", "scopeHash", false),
    policyHash: readString(rec, "policy_hash", "policyHash", false),
    expiresAt: readString(rec, "expires_at", "expiresAt", false),
  };
}

function parsePlanV2PreviewDetails(raw: unknown): PlanV2PreviewDetails {
  const rec = assertRecord(raw, "PlanV2Preview.preview");
  const rawJoin = getField(rec, "join_path", "joinPath");
  const joinPath =
    rawJoin === undefined || rawJoin === null
      ? undefined
      : readArray(rec, "join_path", "joinPath").map((step, idx) =>
          parseJoinStep(step, idx),
        );
  const rulesRaw = getField(rec, "rules");
  const rules =
    rulesRaw === undefined || rulesRaw === null
      ? undefined
      : readStringArray(rec, "rules");
  return {
    tables: readStringArray(rec, "tables"),
    columns: readStringArray(rec, "columns"),
    metrics: readStringArray(rec, "metrics"),
    explanation: readString(rec, "explanation"),
    rules,
    joinPath,
  };
}

export function parsePlanV2Preview(raw: unknown): PlanV2Preview {
  const rec = assertRecord(raw, "PlanV2Preview");
  const status = readEnum(
    rec.status,
    ["preview_ready", "needs_clarification", "rejected"] as const,
    "PlanV2Preview.status",
  );
  const clarRaw = getField(
    rec,
    "clarification_questions",
    "clarificationQuestions",
  );
  const clarificationQuestions =
    clarRaw === undefined || clarRaw === null
      ? undefined
      : readStringArray(
          rec,
          "clarification_questions",
          "clarificationQuestions",
        );
  return {
    planId: readString(rec, "plan_id", "planId", false),
    version: readFiniteNumber(rec, "version"),
    planHash: readString(rec, "plan_hash", "planHash", false),
    scopeHash: readString(rec, "scope_hash", "scopeHash", false),
    policyHash: readString(rec, "policy_hash", "policyHash", false),
    sqlPreview: readNullableString(rec, "sql_preview", "sqlPreview") ?? "",
    preview: parsePlanV2PreviewDetails(getField(rec, "preview")),
    status,
    clarificationQuestions,
    errorMessage: readNullableString(rec, "error_message", "errorMessage"),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseApprovalTokenV2(raw: unknown): ApprovalTokenV2 {
  const rec = assertRecord(raw, "ApprovalTokenV2");
  const status = readEnum(
    rec.status,
    ["approved"] as const,
    "ApprovalTokenV2.status",
  );
  return {
    approvalToken: readString(rec, "approval_token", "approvalToken", false),
    planId: readString(rec, "plan_id", "planId", false),
    sqlSha256: readString(rec, "sql_sha256", "sqlSha256", false),
    scopeHash: readString(rec, "scope_hash", "scopeHash", false),
    policyHash: readString(rec, "policy_hash", "policyHash", false),
    expiresAt: readString(rec, "expires_at", "expiresAt", false),
    status,
  };
}

export function parseSessionTurnV2Response(raw: unknown): SessionTurnV2Response {
  const rec = assertRecord(raw, "SessionTurnV2Response");
  if (getField(rec, "plan_id", "planId") !== undefined && getField(rec, "session_id", "sessionId") === undefined) {
    const plan = parsePlanV2Preview(raw);
    return {
      sessionId: "session-active",
      revision: plan.version,
      status: plan.status,
      plan,
      outcome: null,
    };
  }
  const rawPlan = getField(rec, "plan");
  const rawOutcome = getField(rec, "outcome");
  return {
    sessionId: readString(rec, "session_id", "sessionId", false),
    revision: readFiniteNumber(rec, "revision"),
    status: readString(rec, "status", undefined, false),
    plan:
      rawPlan === undefined || rawPlan === null
        ? null
        : parsePlanV2Preview(rawPlan),
    outcome:
      rawOutcome === undefined || rawOutcome === null
        ? null
        : parsePipelineOutcome(rawOutcome),
  };
}

export function parseConnectionListItem(raw: unknown): ConnectionListItem {
  const rec = assertRecord(raw, "ConnectionListItem");
  return {
    connectionId: readString(rec, "connection_id", "connectionId", false),
    dialect: readString(rec, "dialect", undefined, false),
    allowedSchemas: readStringArray(rec, "allowed_schemas", "allowedSchemas"),
    revision: readFiniteNumber(rec, "revision"),
    enabled: readBoolean(rec, "enabled"),
    ready: readNullableBoolean(rec, "ready"),
  };
}

export function parseConnectionView(raw: unknown): ConnectionView {
  const rec = assertRecord(raw, "ConnectionView");
  const rawConns = readArray(rec, "connections");
  return {
    activeConnectionId: readNullableString(
      rec,
      "active_connection_id",
      "activeConnectionId",
    ),
    connections: rawConns.map((c) => parseConnectionListItem(c)),
    canManageConnections: readBoolean(
      rec,
      "can_manage_connections",
      "canManageConnections",
    ),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseConnectionItemFromCreate(
  raw: unknown,
  connectionId: string,
): ConnectionListItem {
  const rec = assertRecord(raw, "CreateConnectionV2Response");
  if (Array.isArray(rec.connections)) {
    const view = parseConnectionView(rec);
    const match =
      view.connections.find((c) => c.connectionId === connectionId) ??
      view.connections[view.connections.length - 1];
    if (!match) {
      throw new Error(`Bağlantı yanıtında '${connectionId}' bulunamadı.`);
    }
    return match;
  }
  return parseConnectionListItem(raw);
}

export function parseSelectConnectionV2Response(
  raw: unknown,
): SelectConnectionV2Response {
  const rec = assertRecord(raw, "SelectConnectionV2Response");
  const activeConnectionId = readString(
    rec,
    "active_connection_id",
    "activeConnectionId",
    false,
  );
  const directConn = getField(rec, "connection");
  let connection: ConnectionListItem;
  if (directConn !== undefined && directConn !== null) {
    connection = parseConnectionListItem(directConn);
  } else if (Array.isArray(rec.connections)) {
    const view = parseConnectionView(rec);
    const found = view.connections.find(
      (c) => c.connectionId === activeConnectionId,
    );
    if (!found) {
      throw new Error(
        `Seçilen bağlantı '${activeConnectionId}' listede bulunamadı.`,
      );
    }
    connection = found;
  } else {
    throw new Error("connection alanı nesne olmalıdır.");
  }
  return {
    activeConnectionId,
    connection,
    serverScopeRevision: readNullableString(
      rec,
      "server_scope_revision",
      "serverScopeRevision",
    ),
  };
}

export function parseSchemaView(raw: unknown): SchemaView {
  const rec = assertRecord(raw, "SchemaView");
  const entries = readArray(rec, "entries").map((item, idx) => {
    const e = assertRecord(item, `entries[${idx}]`);
    const entry: SchemaExplorerEntry = {
      qualifiedTable: readString(e, "qualified_table", "qualifiedTable", false),
      columnName: readString(e, "column_name", "columnName", false),
      dataType: readString(e, "data_type", "dataType", false),
      nullable: readBoolean(e, "nullable"),
      isPrimaryKey: readBoolean(e, "is_primary_key", "isPrimaryKey"),
      canonicalTerms: readStringArray(
        e,
        "canonical_terms",
        "canonicalTerms",
        true,
      ),
      description: readString(e, "description"),
    };
    return entry;
  });
  return {
    connectionId: readString(rec, "connection_id", "connectionId", false),
    schemaHash: readString(rec, "schema_hash", "schemaHash", false),
    scopeHash: readString(rec, "scope_hash", "scopeHash", false),
    snapshotRevision: readString(
      rec,
      "snapshot_revision",
      "snapshotRevision",
      false,
    ),
    entries,
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseSchemaGraphView(raw: unknown): SchemaGraphView {
  const rec = assertRecord(raw, "SchemaGraphView");
  const nodes: SchemaGraphNode[] = readArray(rec, "nodes").map((n, idx) => {
    const nodeRec = assertRecord(n, `nodes[${idx}]`);
    const columns: SchemaGraphColumn[] = readArray(nodeRec, "columns").map(
      (c, cIdx) => {
        const colRec = assertRecord(c, `nodes[${idx}].columns[${cIdx}]`);
        return {
          name: readString(colRec, "name", undefined, false),
          dataType: readString(colRec, "data_type", "dataType", false),
          isPrimaryKey: readBoolean(colRec, "is_primary_key", "isPrimaryKey"),
        };
      },
    );
    return {
      qualifiedName: readString(
        nodeRec,
        "qualified_name",
        "qualifiedName",
        false,
      ),
      tableName: readString(nodeRec, "table_name", "tableName", false),
      schemaName: readOptionalString(nodeRec, "schema_name", "schemaName"),
      columns,
    };
  });

  const edges: SchemaGraphEdge[] = readArray(rec, "edges").map((e, idx) => {
    const edgeRec = assertRecord(e, `edges[${idx}]`);
    return {
      constraintName: readString(
        edgeRec,
        "constraint_name",
        "constraintName",
        false,
      ),
      fromTable: readString(edgeRec, "from_table", "fromTable", false),
      fromColumns: readStringArray(edgeRec, "from_columns", "fromColumns"),
      toTable: readString(edgeRec, "to_table", "toTable", false),
      toColumns: readStringArray(edgeRec, "to_columns", "toColumns"),
      cardinality: readEnum(
        edgeRec.cardinality,
        CARDINALITIES,
        `edges[${idx}].cardinality`,
      ),
    };
  });

  const deniedRaw = getField(rec, "denied_tables", "deniedTables");
  const deniedTables =
    deniedRaw === undefined || deniedRaw === null
      ? undefined
      : readStringArray(rec, "denied_tables", "deniedTables");

  return {
    connectionId: readString(rec, "connection_id", "connectionId", false),
    scopeHash: readString(rec, "scope_hash", "scopeHash", false),
    nodes,
    edges,
    deniedTables,
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseSqlExplainV2Response(raw: unknown): SqlExplainV2Response {
  const rec = assertRecord(raw, "SqlExplainV2Response");
  const connectionId =
    getField(rec, "connection_id", "connectionId") === undefined
      ? ""
      : readString(rec, "connection_id", "connectionId");
  const explainPlanText =
    getField(rec, "explain_plan_text", "explainPlanText") !== undefined
      ? readString(rec, "explain_plan_text", "explainPlanText")
      : readString(rec, "plan_text", "planText");
  const isReadOnlyVal = getField(rec, "is_read_only", "isReadOnly");
  const isReadOnly =
    isReadOnlyVal === undefined ? true : readBoolean(rec, "is_read_only", "isReadOnly");
  return {
    connectionId,
    explainPlanText,
    isReadOnly,
    checkedAt: readNullableString(rec, "checked_at", "checkedAt"),
  };
}

export function parseKnowledgeDocItem(raw: unknown): KnowledgeDocItem {
  const rec = assertRecord(raw, "KnowledgeDocItem");
  return {
    docId: readString(rec, "doc_id", "docId", false),
    title: readString(rec, "title", undefined, false),
    source: readString(rec, "source"),
    status: readEnum(rec.status, GOVERNANCE_STATUSES, "KnowledgeDocItem.status"),
    version: readFiniteNumber(rec, "version"),
    contentHash: readString(rec, "content_hash", "contentHash", false),
    authorId: readString(rec, "author_id", "authorId", false),
    summary: readString(rec, "summary"),
    containsRawPii: readBoolean(rec, "contains_raw_pii", "containsRawPii"),
  };
}

export function parseKnowledgeView(raw: unknown): KnowledgeView {
  const rec = assertRecord(raw, "KnowledgeView");
  return {
    currentUserId: readString(rec, "current_user_id", "currentUserId", false),
    canApprove: readBoolean(rec, "can_approve", "canApprove"),
    documents: readArray(rec, "documents").map((d) =>
      parseKnowledgeDocItem(d),
    ),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseKnowledgeDocFromTransition(
  raw: unknown,
  docId: string,
): KnowledgeDocItem {
  const rec = assertRecord(raw, "KnowledgeTransitionV2Response");
  if (Array.isArray(rec.documents)) {
    const view = parseKnowledgeView(rec);
    const match = view.documents.find((d) => d.docId === docId);
    if (!match) {
      throw new Error(`Belge yanıtında '${docId}' bulunamadı.`);
    }
    return match;
  }
  return parseKnowledgeDocItem(raw);
}

export function parseMetricItemFromActivation(
  raw: unknown,
  metricId: string,
): MetricItemView {
  const rec = assertRecord(raw, "MetricActivateV2Response");
  if (Array.isArray(rec.metrics)) {
    const view = parseMetricView(rec);
    const match = view.metrics.find((m) => m.metricId === metricId);
    if (!match) {
      throw new Error(`Metrik yanıtında '${metricId}' bulunamadı.`);
    }
    return match;
  }
  return parseMetricItemView(raw);
}

export function parseMetricItemView(raw: unknown): MetricItemView {
  const rec = assertRecord(raw, "MetricItemView");
  return {
    metricId: readString(rec, "metric_id", "metricId", false),
    name: readString(rec, "name", undefined, false),
    version: readFiniteNumber(rec, "version"),
    status: readEnum(rec.status, GOVERNANCE_STATUSES, "MetricItemView.status"),
    formulaText: readString(rec, "formula_text", "formulaText", false),
    previousVersionFormula: readOptionalString(
      rec,
      "previous_version_formula",
      "previousVersionFormula",
    ),
    grain: readStringArray(rec, "grain"),
    lineageSources: readStringArray(rec, "lineage_sources", "lineageSources"),
  };
}

export function parseMetricView(raw: unknown): MetricView {
  const rec = assertRecord(raw, "MetricView");
  return {
    canActivateMetric: readBoolean(
      rec,
      "can_activate_metric",
      "canActivateMetric",
    ),
    metrics: readArray(rec, "metrics").map((m) => parseMetricItemView(m)),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseRuntimeView(raw: unknown): RuntimeView {
  const rec = assertRecord(raw, "RuntimeView");
  const availableProfiles: RuntimeProfileOption[] = readArray(
    rec,
    "available_profiles",
    "availableProfiles",
  ).map((p, idx) => {
    const pRec = assertRecord(p, `available_profiles[${idx}]`);
    return {
      profileId: readString(pRec, "profile_id", "profileId", false),
      displayName: readString(pRec, "display_name", "displayName", false),
      estimatedVramMib: readFiniteNumber(
        pRec,
        "estimated_vram_mib",
        "estimatedVramMib",
      ),
      licenseCompliant: readBoolean(
        pRec,
        "license_compliant",
        "licenseCompliant",
      ),
    };
  });

  const rawLease = getField(rec, "active_lease", "activeLease");
  let activeLease: RuntimeLeaseInfo | null = null;
  if (rawLease !== undefined && rawLease !== null) {
    const leaseRec = assertRecord(rawLease, "active_lease");
    activeLease = {
      leaseId: readString(leaseRec, "lease_id", "leaseId", false),
      holderTenantId: readString(
        leaseRec,
        "holder_tenant_id",
        "holderTenantId",
        false,
      ),
      activeModelId: readString(
        leaseRec,
        "active_model_id",
        "activeModelId",
        false,
      ),
    };
  }

  return {
    activeProfileId: readNullableString(
      rec,
      "active_profile_id",
      "activeProfileId",
    ),
    availableProfiles,
    vramBudgetMib: readFiniteNumber(rec, "vram_budget_mib", "vramBudgetMib"),
    processVramMib: readNullableFiniteNumber(
      rec,
      "process_vram_mib",
      "processVramMib",
    ),
    deviceVramMib: readNullableFiniteNumber(
      rec,
      "device_vram_mib",
      "deviceVramMib",
    ),
    queueDepth: readNullableFiniteNumber(rec, "queue_depth", "queueDepth"),
    activeLease,
    canSwapModel: readBoolean(rec, "can_swap_model", "canSwapModel"),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseRoleScopeSummary(raw: unknown): RoleScopeSummary {
  const rec = assertRecord(raw, "RoleScopeSummary");
  return {
    roleName: readString(rec, "role_name", "roleName", false),
    allowedTables: readStringArray(rec, "allowed_tables", "allowedTables"),
    deniedColumns: readStringArray(rec, "denied_columns", "deniedColumns"),
    maxRows: readFiniteNumber(rec, "max_rows", "maxRows"),
  };
}

export function parseRoleSummaryFromPolicy(
  raw: unknown,
  roleName: string,
): RoleScopeSummary {
  const rec = assertRecord(raw, "UpdateRoleMaxRowsV2Response");
  if (Array.isArray(rec.roles)) {
    const view = parsePolicyView(rec);
    const match = view.roles.find((r) => r.roleName === roleName);
    if (!match) {
      throw new Error(`Politika yanıtında '${roleName}' rolü bulunamadı.`);
    }
    return match;
  }
  return parseRoleScopeSummary(raw);
}

export function parsePolicyView(raw: unknown): PolicyView {
  const rec = assertRecord(raw, "PolicyView");
  const pairedScenarios: PairedScenarioPreview[] = readArray(
    rec,
    "paired_scenarios",
    "pairedScenarios",
  ).map((s, idx) => {
    const sRec = assertRecord(s, `paired_scenarios[${idx}]`);
    const authVerdict = getField(
      sRec,
      "authorized_verdict",
      "authorizedVerdict",
    );
    const unauthVerdict = getField(
      sRec,
      "unauthorized_verdict",
      "unauthorizedVerdict",
    );
    return {
      caseId: readString(sRec, "case_id", "caseId", false),
      question: readString(sRec, "question", undefined, false),
      authorizedVerdict: readEnum(
        authVerdict,
        ["approved", "rejected"] as const,
        "authorized_verdict",
      ),
      unauthorizedVerdict: readEnum(
        unauthVerdict,
        ["approved", "rejected"] as const,
        "unauthorized_verdict",
      ),
    };
  });

  const rawPolicyRev = getField(rec, "policy_revision", "policyRevision");
  const policyRevision =
    rawPolicyRev === undefined || rawPolicyRev === null
      ? undefined
      : typeof rawPolicyRev === "string" || typeof rawPolicyRev === "number"
        ? String(rawPolicyRev)
        : undefined;

  return {
    isAdmin: readBoolean(rec, "is_admin", "isAdmin"),
    policyRevision,
    serverAuthoritativeNotice: readString(
      rec,
      "server_authoritative_notice",
      "serverAuthoritativeNotice",
    ),
    roles: readArray(rec, "roles").map((r) => parseRoleScopeSummary(r)),
    pairedScenarios,
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseBenchmarkRunRecord(raw: unknown): BenchmarkRunRecord {
  const rec = assertRecord(raw, "BenchmarkRunRecord");
  const rawStatus = getField(rec, "status");
  const status =
    rawStatus === undefined || rawStatus === null
      ? undefined
      : readEnum(
          rawStatus,
          BENCHMARK_JOB_STATUSES,
          "BenchmarkRunRecord.status",
        );
  return {
    runId: readString(rec, "run_id", "runId", false),
    mode: readEnum(rec.mode, BENCHMARK_MODES, "BenchmarkRunRecord.mode"),
    datasetId: readString(rec, "dataset_id", "datasetId", false),
    profileId: readString(rec, "profile_id", "profileId", false),
    exRate: readNullableFiniteNumber(rec, "ex_rate", "exRate"),
    status,
  };
}

export function parseBenchmarkRunFromLaunch(
  raw: unknown,
  datasetId: string,
  profileId: string,
): BenchmarkRunRecord {
  const rec = assertRecord(raw, "LaunchBenchmarkV2Response");
  if (Array.isArray(rec.previous_runs) || Array.isArray(rec.previousRuns)) {
    const view = parseExperimentView(rec);
    const match =
      view.previousRuns.find(
        (r) => r.datasetId === datasetId && r.profileId === profileId,
      ) ?? view.previousRuns[0];
    if (!match) {
      throw new Error("Başlatılan benchmark kaydı yanıtta bulunamadı.");
    }
    return match;
  }
  return parseBenchmarkRunRecord(raw);
}

export function parseCancelBenchmarkV2Response(
  raw: unknown,
  expectedRunId?: string,
): CancelBenchmarkV2Response {
  const rec = assertRecord(raw, "CancelBenchmarkV2Response");
  if (Array.isArray(rec.previous_runs) || Array.isArray(rec.previousRuns)) {
    const view = parseExperimentView(rec);
    const match =
      (expectedRunId
        ? view.previousRuns.find((r) => r.runId === expectedRunId)
        : undefined) ?? view.previousRuns[0];
    if (!match) {
      throw new Error("İptal edilen benchmark kaydı bulunamadı.");
    }
    const status = match.status ?? "canceled";
    return {
      runId: match.runId,
      status,
      cancelled: status === "canceled" || status === "cancelled",
    };
  }
  return {
    runId: readString(rec, "run_id", "runId", false),
    status: readString(rec, "status", undefined, false),
    cancelled: readBoolean(rec, "cancelled"),
  };
}

export function parseExperimentView(raw: unknown): ExperimentView {
  const rec = assertRecord(raw, "ExperimentView");
  const availableDatasets: BenchmarkDatasetOption[] = readArray(
    rec,
    "available_datasets",
    "availableDatasets",
  ).map((d, idx) => {
    const dRec = assertRecord(d, `available_datasets[${idx}]`);
    const splitRaw = getField(dRec, "split_role", "splitRole");
    return {
      datasetId: readString(dRec, "dataset_id", "datasetId", false),
      splitRole: readEnum(
        splitRaw,
        SPLIT_ROLES,
        `available_datasets[${idx}].split_role`,
      ),
      sampleCount: readFiniteNumber(dRec, "sample_count", "sampleCount"),
    };
  });

  return {
    splitManifestReady: readBoolean(
      rec,
      "split_manifest_ready",
      "splitManifestReady",
    ),
    finalGpuGateApproved: readBoolean(
      rec,
      "final_gpu_gate_approved",
      "finalGpuGateApproved",
    ),
    availableDatasets,
    availableProfiles: readStringArray(
      rec,
      "available_profiles",
      "availableProfiles",
    ),
    previousRuns: readArray(rec, "previous_runs", "previousRuns").map((r) =>
      parseBenchmarkRunRecord(r),
    ),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

function parseComparisonRunCard(
  raw: unknown,
  labelName: string,
): ComparisonRunCard {
  const rec = assertRecord(raw, labelName);
  const splitScopeRaw = getField(rec, "split_scope", "splitScope");
  return {
    runId: readString(rec, "run_id", "runId", false),
    label: readString(rec, "label", undefined, false),
    datasetName: readString(rec, "dataset_name", "datasetName", false),
    sampleSize: readFiniteNumber(rec, "sample_size", "sampleSize"),
    splitScope: readEnum(
      splitScopeRaw,
      ["pilot", "full"] as const,
      `${labelName}.split_scope`,
    ),
    exRate: readNullableFiniteNumber(rec, "ex_rate", "exRate"),
    exDenominator: readFiniteNumber(rec, "ex_denominator", "exDenominator"),
    ciLow: readNullableFiniteNumber(rec, "ci_low", "ciLow"),
    ciHigh: readNullableFiniteNumber(rec, "ci_high", "ciHigh"),
    p95LatencyMs: readNullableFiniteNumber(
      rec,
      "p95_latency_ms",
      "p95LatencyMs",
    ),
    gitSha: readString(rec, "git_sha", "gitSha"),
    splitHash: readNullableString(rec, "split_hash", "splitHash"),
    sampleIdHash: readNullableString(rec, "sample_id_hash", "sampleIdHash"),
    metricVersion: readNullableString(rec, "metric_version", "metricVersion"),
    evaluatorVersion: readNullableString(
      rec,
      "evaluator_version",
      "evaluatorVersion",
    ),
    isDirty: readNullableBoolean(rec, "is_dirty", "isDirty"),
    paired: readNullableBoolean(rec, "paired"),
  };
}

export function parseComparisonView(raw: unknown): ComparisonView {
  const rec = assertRecord(raw, "ComparisonView");
  return {
    baseline: parseComparisonRunCard(rec.baseline, "baseline"),
    candidate: parseComparisonRunCard(rec.candidate, "candidate"),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseAuditView(raw: unknown): AuditView {
  const rec = assertRecord(raw, "AuditView");
  const events: AuditTimelineEvent[] = readArray(rec, "events").map(
    (ev, idx) => {
      const eRec = assertRecord(ev, `events[${idx}]`);
      return {
        eventId: readString(eRec, "event_id", "eventId", false),
        requestId: readString(eRec, "request_id", "requestId", false),
        tenantId: readString(eRec, "tenant_id", "tenantId", false),
        stage: readString(eRec, "stage", undefined, false),
        status: readString(eRec, "status", undefined, false),
        timestamp: readString(eRec, "timestamp", undefined, false),
        sanitizedDetail: readString(
          eRec,
          "sanitized_detail",
          "sanitizedDetail",
        ),
        containsRawPrompt: readOptionalBoolean(
          eRec,
          "contains_raw_prompt",
          "containsRawPrompt",
        ),
      };
    },
  );
  return {
    currentTenantId: readString(
      rec,
      "current_tenant_id",
      "currentTenantId",
      false,
    ),
    canViewGlobalMetrics: readBoolean(
      rec,
      "can_view_global_metrics",
      "canViewGlobalMetrics",
    ),
    globalRequestsTotal: readNullableFiniteNumber(
      rec,
      "global_requests_total",
      "globalRequestsTotal",
    ),
    globalSecurityViolationsTotal: readNullableFiniteNumber(
      rec,
      "global_security_violations_total",
      "globalSecurityViolationsTotal",
    ),
    events,
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseMetricsSnapshotView(raw: unknown): MetricsSnapshotView {
  const rec = assertRecord(raw, "MetricsSnapshotView");
  return {
    enabled: readBoolean(rec, "enabled"),
    requestsTotal: readNullableFiniteNumber(
      rec,
      "requests_total",
      "requestsTotal",
    ),
    retriesTotal: readNullableFiniteNumber(
      rec,
      "retries_total",
      "retriesTotal",
    ),
    securityViolationsTotal: readNullableFiniteNumber(
      rec,
      "security_violations_total",
      "securityViolationsTotal",
    ),
    clarificationsTotal: readNullableFiniteNumber(
      rec,
      "clarifications_total",
      "clarificationsTotal",
    ),
    templateBypassesTotal: readNullableFiniteNumber(
      rec,
      "template_bypasses_total",
      "templateBypassesTotal",
    ),
    outcomesByStatus: readRecordOfNumbers(
      rec,
      "outcomes_by_status",
      "outcomesByStatus",
    ),
    routingModes: readRecordOfNumbers(rec, "routing_modes", "routingModes"),
    otelEnabled: readNullableBoolean(rec, "otel_enabled", "otelEnabled"),
  };
}

export function parseDashboardView(raw: unknown): DashboardView {
  const rec = assertRecord(raw, "DashboardView");
  const kpis: DashboardKpiItem[] = readArray(rec, "kpis").map((k, idx) => {
    const kRec = assertRecord(k, `kpis[${idx}]`);
    return {
      metricId: readString(kRec, "metric_id", "metricId", false),
      name: readString(kRec, "name", undefined, false),
      version: readFiniteNumber(kRec, "version"),
      formattedValue: readString(kRec, "formatted_value", "formattedValue"),
      unit: readString(kRec, "unit"),
      targetReference: readNullableString(
        kRec,
        "target_reference",
        "targetReference",
      ),
    };
  });

  const widgets: DashboardWidgetCard[] = readArray(rec, "widgets").map(
    (w, idx) => {
      const wRec = assertRecord(w, `widgets[${idx}]`);
      const chartKindRaw = getField(wRec, "chart_kind", "chartKind");
      const labels = readStringArray(wRec, "labels");
      const values = readNumberArray(wRec, "values");
      if (labels.length !== values.length) {
        throw new Error(
          `widgets[${idx}] labels (${labels.length}) ve values (${values.length}) uzunlukları eşleşmiyor.`,
        );
      }
      return {
        widgetId: readString(wRec, "widget_id", "widgetId", false),
        title: readString(wRec, "title", undefined, false),
        chartKind: readEnum(
          chartKindRaw,
          CHART_KINDS,
          `widgets[${idx}].chart_kind`,
        ),
        labels,
        values,
        truncated: readBoolean(wRec, "truncated"),
        grandTotalLabel: readNullableString(
          wRec,
          "grand_total_label",
          "grandTotalLabel",
        ),
        partialTotalLabel: readNullableString(
          wRec,
          "partial_total_label",
          "partialTotalLabel",
        ),
        drillableLevel: readOptionalString(
          wRec,
          "drillable_level",
          "drillableLevel",
        ),
      };
    },
  );

  return {
    dashboardId: readString(rec, "dashboard_id", "dashboardId", false),
    title: readString(rec, "title", undefined, false),
    version: readFiniteNumber(rec, "version"),
    planHash: readString(rec, "plan_hash", "planHash", false),
    schemaHash: readString(rec, "schema_hash", "schemaHash", false),
    kpis,
    widgets,
    canExport: readBoolean(rec, "can_export", "canExport"),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseExportArtifact(raw: unknown): ExportArtifact {
  const rec = assertRecord(raw, "ExportArtifact");
  const exportId =
    getField(rec, "export_id", "exportId") !== undefined
      ? readString(rec, "export_id", "exportId", false)
      : readString(rec, "grant_id", "grantId", false);
  const rawFormat =
    getField(rec, "format") !== undefined
      ? getField(rec, "format")
      : getField(rec, "export_format", "exportFormat");
  const format = readEnum(
    rawFormat,
    ["csv", "pdf"] as const,
    "ExportArtifact.format",
  );
  const contentType =
    getField(rec, "content_type", "contentType") !== undefined
      ? readString(rec, "content_type", "contentType", false)
      : readString(rec, "media_type", "mediaType", false);
  const rowCountField = getField(rec, "row_count", "rowCount");
  const rowCount =
    rowCountField === undefined ? 0 : readFiniteNumber(rec, "row_count", "rowCount");
  const truncatedField = getField(rec, "truncated");
  const truncated = truncatedField === undefined ? false : readBoolean(rec, "truncated");
  const policyHash =
    getField(rec, "policy_hash", "policyHash") !== undefined
      ? readString(rec, "policy_hash", "policyHash", false)
      : readString(rec, "scope_hash", "scopeHash", false);
  const expiresAt =
    getField(rec, "expires_at", "expiresAt") !== undefined
      ? readString(rec, "expires_at", "expiresAt", false)
      : readString(rec, "grant_expires_at", "grantExpiresAt", false);
  const inlineContent =
    readNullableString(rec, "inline_content", "inlineContent") ??
    readNullableString(rec, "content") ??
    readNullableString(rec, "content_base64", "contentBase64");

  return {
    exportId,
    format,
    filename: readString(rec, "filename", undefined, false),
    contentType,
    rowCount,
    truncated,
    policyHash,
    expiresAt,
    downloadUrl: readNullableString(rec, "download_url", "downloadUrl"),
    inlineContent,
  };
}

export function parseHistoryView(raw: unknown): HistoryView {
  const rec = assertRecord(raw, "HistoryView");
  const items: ScopedHistoryItem[] = readArray(rec, "items").map(
    (item, idx) => {
      const iRec = assertRecord(item, `items[${idx}]`);
      return {
        requestId: readString(iRec, "request_id", "requestId", false),
        tenantId: readString(iRec, "tenant_id", "tenantId", false),
        userId: readString(iRec, "user_id", "userId", false),
        question: readString(iRec, "question", undefined, false),
        connectionId: readString(iRec, "connection_id", "connectionId", false),
        planHash: readString(iRec, "plan_hash", "planHash", false),
        executedAt: readString(iRec, "executed_at", "executedAt", false),
        expiresAt: readString(iRec, "expires_at", "expiresAt", false),
        isExpired: readOptionalBoolean(iRec, "is_expired", "isExpired"),
      };
    },
  );
  return {
    currentTenantId: readString(
      rec,
      "current_tenant_id",
      "currentTenantId",
      false,
    ),
    currentUserId: readString(rec, "current_user_id", "currentUserId", false),
    sessionActive: readBoolean(rec, "session_active", "sessionActive"),
    roleRevoked: readBoolean(rec, "role_revoked", "roleRevoked"),
    items,
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseHistoryClearV2Response(
  raw: unknown,
): HistoryClearV2Response {
  const rec = assertRecord(raw, "HistoryClearV2Response");
  if (Array.isArray(rec.items)) {
    return {
      clearedCount: rec.items.length,
      clearedAt: new Date().toISOString(),
    };
  }
  return {
    clearedCount: readFiniteNumber(rec, "cleared_count", "clearedCount"),
    clearedAt: readString(rec, "cleared_at", "clearedAt", false),
  };
}

export function parseSettingsView(raw: unknown): SettingsView {
  const rec = assertRecord(raw, "SettingsView");
  return {
    releaseId: readString(rec, "release_id", "releaseId", false),
    version: readString(rec, "version", undefined, false),
    offlineModeEnforced: readBoolean(
      rec,
      "offline_mode_enforced",
      "offlineModeEnforced",
    ),
    wheelsVerified: readBoolean(rec, "wheels_verified", "wheelsVerified"),
    modelsVerified: readBoolean(rec, "models_verified", "modelsVerified"),
    externalNetworkCalls: readFiniteNumber(
      rec,
      "external_network_calls",
      "externalNetworkCalls",
    ),
    securityGatePassed: readBoolean(
      rec,
      "security_gate_passed",
      "securityGatePassed",
    ),
    scenariosPassed: readFiniteNumber(
      rec,
      "scenarios_passed",
      "scenariosPassed",
    ),
    scenariosTotal: readFiniteNumber(rec, "scenarios_total", "scenariosTotal"),
    rollbackTag: readString(rec, "rollback_tag", "rollbackTag"),
    highContrastEnabled: readBoolean(
      rec,
      "high_contrast_enabled",
      "highContrastEnabled",
    ),
    isSyntheticFixture: readOptionalBoolean(
      rec,
      "is_synthetic_fixture",
      "isSyntheticFixture",
    ),
  };
}

export function parseReleaseActionV2Response(
  raw: unknown,
): ReleaseActionV2Response {
  const rec = assertRecord(raw, "ReleaseActionV2Response");
  const releaseId = readString(rec, "release_id", "releaseId", false);
  const directStatus = getField(rec, "status");
  if (typeof directStatus === "string") {
    return {
      releaseId,
      status: readString(rec, "status", undefined, false),
      activeTag: readString(rec, "active_tag", "activeTag", false),
      updatedAt: readString(rec, "updated_at", "updatedAt", false),
    };
  }
  const rolledBackTo = readOptionalString(rec, "rolled_back_to", "rolledBackTo");
  const approved = readOptionalBoolean(rec, "approved");
  const fallbackTag =
    rolledBackTo ??
    readOptionalString(rec, "version") ??
    readOptionalString(rec, "rollback_tag", "rollbackTag") ??
    releaseId;
  return {
    releaseId,
    status: rolledBackTo
      ? "rolled_back"
      : approved
        ? "approved"
        : "completed",
    activeTag: fallbackTag,
    updatedAt: new Date().toISOString(),
  };
}
