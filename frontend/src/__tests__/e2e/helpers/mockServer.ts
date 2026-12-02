import { vi } from "vitest";
import {
  ACTOR_PROFILES,
  ACTOR_TOKENS,
  FIXED_CLOCK_ISO,
  FUTURE_EXPIRY_ISO,
  createAuditFixture,
  createBenchmarksFixture,
  createCompareFixture,
  createConnectionsFixture,
  createDashboardFixture,
  createHistoryFixture,
  createKnowledgeFixture,
  createMetricsFixture,
  createPolicyFixture,
  createRuntimeFixture,
  createSchemaFixture,
  createSchemaGraphFixture,
  createSettingsFixture,
  type ActorKey,
  type AuditWire,
  type AuthMeWire,
  type BenchmarksWire,
  type CompareWire,
  type ConnectionsWire,
  type DashboardWire,
  type ExportArtifactWire,
  type GlobalMetricsWire,
  type HistoryWire,
  type KnowledgeWire,
  type MetricsCatalogWire,
  type PipelineOutcomeWire,
  type PlanApprovalWire,
  type PlanPreviewWire,
  type PolicyWire,
  type ReadyDetailsWire,
  type ReadyWire,
  type RuntimeWire,
  type SchemaGraphWire,
  type SchemaWire,
  type SettingsReleaseWire,
  type SqlExplainWire,
} from "./wireFixtures";

export interface RecordedRequest {
  readonly id: number;
  readonly method: string;
  readonly url: string;
  readonly path: string;
  readonly headers: Record<string, string>;
  readonly body: unknown;
  readonly signal: AbortSignal | undefined;
  aborted: boolean;
}

export interface DeferredHandle {
  readonly request: RecordedRequest;
  readonly resolveJson: (
    payload: unknown,
    status?: number,
    headers?: Record<string, string>,
  ) => void;
  readonly resolveResponse: (response: Response) => void;
  readonly reject: (err: unknown) => void;
}

export type RouteOverrideHandler = (
  req: RecordedRequest,
  server: StudioMockServer,
) => Response | Promise<Response>;

interface StoredPlanRecord {
  readonly planId: string;
  readonly tenantId: string;
  readonly ownerActorId: string;
  readonly connectionId: string;
  readonly question: string;
  readonly sql: string;
  readonly version: number;
  readonly planHash: string;
  readonly scopeHash: string;
  readonly policyHash: string;
  readonly status: "preview_ready" | "needs_clarification" | "rejected";
  approvalToken: string | null;
  consumed: boolean;
  executedSqlBytes: string | null;
}

export function jsonWireResponse(
  payload: unknown,
  status = 200,
  extraHeaders: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...extraHeaders,
    },
  });
}

function normalizeUrlAndPath(input: RequestInfo | URL): {
  url: string;
  path: string;
  isExternal: boolean;
} {
  const rawUrl =
    typeof input === "string"
      ? input
      : input instanceof URL
        ? input.toString()
        : input.url;

  const currentOrigin =
    typeof window !== "undefined" && window.location?.origin
      ? window.location.origin
      : "http://localhost";

  if (/^https?:\/\//i.test(rawUrl)) {
    const parsed = new URL(rawUrl);
    const isExternal = parsed.origin !== currentOrigin;
    const stripped = parsed.pathname.replace(/^\/api(?=\/|$)/, "") || "/";
    return {
      url: rawUrl,
      path: `${stripped}${parsed.search}`,
      isExternal,
    };
  }

  const parsedRelative = new URL(rawUrl, currentOrigin);
  const stripped = parsedRelative.pathname.replace(/^\/api(?=\/|$)/, "") || "/";
  return {
    url: rawUrl,
    path: `${stripped}${parsedRelative.search}`,
    isExternal: false,
  };
}

function normalizeHeaders(headersInit: HeadersInit | undefined): Record<string, string> {
  const result: Record<string, string> = {};
  if (!headersInit) {
    return result;
  }
  const h = new Headers(headersInit);
  h.forEach((value, key) => {
    result[key.toLowerCase()] = value;
  });
  return result;
}

function parseJsonBody(body: BodyInit | null | undefined): unknown {
  if (typeof body !== "string") {
    return null;
  }
  try {
    return JSON.parse(body) as unknown;
  } catch {
    return body;
  }
}

export class StudioMockServer {
  public readonly requests: RecordedRequest[] = [];
  public readonly externalBlockedRequests: string[] = [];
  public readonly capturedExportBlobs: {
    readonly url: string;
    readonly type: string;
    readonly text: string;
  }[] = [];
  public readonly revokedObjectUrls: string[] = [];
  public readonly copiedClipboardTexts: string[] = [];

  public llmGenerationCount = 0;
  public l7ExecutionCount = 0;

  private nextReqId = 1;
  private planSeq = 1;
  private benchmarkSeq = 2;
  private exportSeq = 1;

  private readonly plans = new Map<string, StoredPlanRecord>();
  private readonly connectionsByTenant = new Map<string, ConnectionsWire>();
  private readonly knowledgeByTenant = new Map<string, KnowledgeWire>();
  private readonly metricsByTenant = new Map<string, MetricsCatalogWire>();
  private readonly runtimeState: RuntimeWire;
  private readonly policyByTenant = new Map<string, PolicyWire>();
  private readonly benchmarksState: BenchmarksWire;
  private compareState: CompareWire;
  private readonly auditByTenant = new Map<string, AuditWire>();
  private readonly dashboardByTenant = new Map<string, DashboardWire>();
  private readonly historyByTenant = new Map<string, HistoryWire>();
  private settingsState: SettingsReleaseWire;
  private healthStatus = "ok";
  private readyState: ReadyWire = { status: "ready", ready: true };
  private readyDetailsState: ReadyDetailsWire = {
    status: "ok",
    ready: true,
    checked_at: FIXED_CLOCK_ISO,
    components: [
      { name: "database", status: "ok", message: "PostgreSQL bağlantısı etkin" },
      { name: "model_engine", status: "ok", message: "Qwen2.5-Coder 7B hazır" },
    ],
    queue_depth: 1,
    active_model_profile: "qwen2.5-coder-7b-q4",
    database_status: "ok",
    is_synthetic_fixture: true,
  };

  private readonly overrides: Array<{
    readonly method: string;
    readonly match: RegExp;
    readonly once: boolean;
    readonly handler: RouteOverrideHandler;
  }> = [];

  private readonly deferredRoutes: Array<{
    readonly method: string;
    readonly match: RegExp;
    readonly onMatch: (handle: DeferredHandle) => void;
  }> = [];

  private roleRevokedForTokens = new Set<string>();
  private originalUrlCreate: typeof URL.createObjectURL | undefined;
  private originalUrlRevoke: typeof URL.revokeObjectURL | undefined;
  private originalClipboard: Clipboard | undefined;

  public constructor() {
    this.connectionsByTenant.set("tenant-a", createConnectionsFixture("tenant-a"));
    this.connectionsByTenant.set("tenant-b", createConnectionsFixture("tenant-b"));
    this.knowledgeByTenant.set("tenant-a", createKnowledgeFixture("steward-a", true));
    this.knowledgeByTenant.set("tenant-b", createKnowledgeFixture("analyst-b", false));
    this.metricsByTenant.set("tenant-a", createMetricsFixture(true));
    this.metricsByTenant.set("tenant-b", createMetricsFixture(false));
    this.runtimeState = createRuntimeFixture(true, false);
    this.policyByTenant.set("tenant-a", createPolicyFixture(true, "pol-rev-1"));
    this.policyByTenant.set("tenant-b", createPolicyFixture(false, "pol-rev-1"));
    this.benchmarksState = createBenchmarksFixture();
    this.compareState = createCompareFixture(true);
    this.auditByTenant.set("tenant-a", createAuditFixture("tenant-a", true));
    this.auditByTenant.set("tenant-b", createAuditFixture("tenant-b", false));
    this.dashboardByTenant.set("tenant-a", createDashboardFixture(true, false));
    this.dashboardByTenant.set("tenant-b", createDashboardFixture(false, false));
    this.historyByTenant.set("tenant-a", createHistoryFixture("tenant-a", "analyst-a"));
    this.historyByTenant.set("tenant-b", createHistoryFixture("tenant-b", "analyst-b"));
    this.settingsState = createSettingsFixture(true);
  }

  public install(): void {
    const fetchMock = vi.fn(
      (input: RequestInfo | URL, init?: RequestInit): Promise<Response> =>
        this.handleFetch(input, init),
    );
    vi.stubGlobal("fetch", fetchMock);

    this.originalUrlCreate = URL.createObjectURL;
    this.originalUrlRevoke = URL.revokeObjectURL;

    let blobCounter = 1;
    const createObjectURLSpy = vi.fn((blob: Blob | MediaSource): string => {
      const url = `blob:trsql-e2e-${blobCounter++}`;
      if (blob instanceof Blob) {
        void blob.text().then((text) => {
          this.capturedExportBlobs.push({ url, type: blob.type, text });
        });
      }
      return url;
    });
    const revokeObjectURLSpy = vi.fn((url: string): void => {
      this.revokedObjectUrls.push(url);
    });

    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      writable: true,
      value: createObjectURLSpy,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      writable: true,
      value: revokeObjectURLSpy,
    });

    this.originalClipboard = navigator.clipboard;
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: vi.fn(async (text: string) => {
          this.copiedClipboardTexts.push(text);
        }),
        readText: vi.fn(async () => this.copiedClipboardTexts.at(-1) ?? ""),
      },
    });

    vi.stubGlobal(
      "matchMedia",
      vi.fn((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    );
  }

  public teardown(): void {
    vi.unstubAllGlobals();
    if (this.originalUrlCreate !== undefined) {
      Object.defineProperty(URL, "createObjectURL", {
        configurable: true,
        writable: true,
        value: this.originalUrlCreate,
      });
    }
    if (this.originalUrlRevoke !== undefined) {
      Object.defineProperty(URL, "revokeObjectURL", {
        configurable: true,
        writable: true,
        value: this.originalUrlRevoke,
      });
    }
    if (this.originalClipboard !== undefined) {
      Object.defineProperty(navigator, "clipboard", {
        configurable: true,
        value: this.originalClipboard,
      });
    }
  }

  public overrideRoute(
    method: string,
    match: RegExp,
    handler: RouteOverrideHandler,
    once = false,
  ): void {
    this.overrides.unshift({
      method: method.toUpperCase(),
      match,
      once,
      handler,
    });
  }

  public deferRoute(method: string, match: RegExp): Promise<DeferredHandle> {
    return new Promise<DeferredHandle>((notifyMatched) => {
      this.deferredRoutes.push({
        method: method.toUpperCase(),
        match,
        onMatch: notifyMatched,
      });
    });
  }

  public setReadyState(ready: ReadyWire, details?: Partial<ReadyDetailsWire>): void {
    this.readyState = ready;
    this.readyDetailsState = {
      ...this.readyDetailsState,
      ...details,
    };
  }

  public setCompareState(compare: CompareWire): void {
    this.compareState = compare;
  }

  public setDashboardState(tenantId: string, dashboard: DashboardWire): void {
    this.dashboardByTenant.set(tenantId, dashboard);
  }

  public setSettingsState(settings: SettingsReleaseWire): void {
    this.settingsState = settings;
  }

  public revokeActorToken(actor: ActorKey): void {
    this.roleRevokedForTokens.add(ACTOR_TOKENS[actor]);
  }

  public setRuntimeLease(hasLease: boolean): void {
    const updated: RuntimeWire = {
      ...this.runtimeState,
      active_lease: hasLease
        ? {
            lease_id: "lease-active-1",
            holder_tenant_id: "tenant-a",
            active_model_id: this.runtimeState.active_profile_id ?? "qwen2.5-coder-7b-q4",
          }
        : null,
    };
    Object.assign(this.runtimeState, updated);
  }

  public requestsMatching(method: string, match: RegExp): RecordedRequest[] {
    return this.requests.filter(
      (r) => r.method === method.toUpperCase() && match.test(r.path),
    );
  }

  private resolveActor(headers: Record<string, string>): AuthMeWire | null {
    const auth = headers["authorization"];
    if (!auth || !auth.startsWith("Bearer ")) {
      return null;
    }
    const token = auth.slice("Bearer ".length).trim();
    if (!token || this.roleRevokedForTokens.has(token)) {
      return null;
    }
    const entry = (Object.entries(ACTOR_TOKENS) as Array<[ActorKey, string]>).find(
      ([, tok]) => tok === token,
    );
    if (!entry) {
      return null;
    }
    const base = ACTOR_PROFILES[entry[0]];
    const pol = this.policyByTenant.get(base.tenant_id);
    return {
      ...base,
      policy_revision: pol?.policy_revision ?? base.policy_revision,
    };
  }

  private async handleFetch(
    input: RequestInfo | URL,
    init?: RequestInit,
  ): Promise<Response> {
    const { url, path, isExternal } = normalizeUrlAndPath(input);
    const method = (init?.method ?? "GET").toUpperCase();
    const headers = normalizeHeaders(init?.headers);
    const body = parseJsonBody(init?.body);
    const signal = init?.signal ?? undefined;

    if (isExternal) {
      this.externalBlockedRequests.push(url);
      throw new TypeError(`Offline policy blocked external request: ${url}`);
    }

    const record: RecordedRequest = {
      id: this.nextReqId++,
      method,
      url,
      path,
      headers,
      body,
      signal,
      aborted: Boolean(signal?.aborted),
    };
    if (signal) {
      signal.addEventListener("abort", () => {
        record.aborted = true;
      });
    }
    this.requests.push(record);

    const deferredIdx = this.deferredRoutes.findIndex(
      (d) => d.method === method && d.match.test(path),
    );
    if (deferredIdx !== -1) {
      const [deferred] = this.deferredRoutes.splice(deferredIdx, 1);
      return new Promise<Response>((resolve, reject) => {
        deferred.onMatch({
          request: record,
          resolveJson: (payload, status = 200, extraHeaders = {}) =>
            resolve(jsonWireResponse(payload, status, extraHeaders)),
          resolveResponse: resolve,
          reject,
        });
      });
    }

    const overrideIdx = this.overrides.findIndex(
      (o) => o.method === method && o.match.test(path),
    );
    if (overrideIdx !== -1) {
      const ov = this.overrides[overrideIdx];
      if (ov.once) {
        this.overrides.splice(overrideIdx, 1);
      }
      return await ov.handler(record, this);
    }

    return this.routeBuiltin(record);
  }

  private routeBuiltin(req: RecordedRequest): Response {
    const pathOnly = req.path.split("?")[0];

    if (req.method === "GET" && (pathOnly === "/health" || pathOnly === "/live")) {
      return jsonWireResponse({ status: this.healthStatus });
    }
    if (req.method === "GET" && pathOnly === "/ready") {
      return jsonWireResponse(
        this.readyState,
        this.readyState.ready ? 200 : 503,
      );
    }

    const actor = this.resolveActor(req.headers);
    if (!actor) {
      return jsonWireResponse(
        { detail: "Kimlik doğrulaması gerekli veya oturum süresi doldu." },
        401,
      );
    }

    if (req.method === "GET" && pathOnly === "/v2/auth/me") {
      return jsonWireResponse(actor);
    }

    if (req.method === "GET" && pathOnly === "/ready/details") {
      if (!actor.roles.includes("admin") && !actor.roles.includes("operator")) {
        return jsonWireResponse(
          { detail: "Hazırlık ayrıntıları yalnızca yönetici/operatör rolüne açıktır." },
          403,
        );
      }
      return jsonWireResponse(
        this.readyDetailsState,
        this.readyDetailsState.ready === false ? 503 : 200,
      );
    }

    // Connections
    if (req.method === "GET" && pathOnly === "/v2/connections") {
      const base =
        this.connectionsByTenant.get(actor.tenant_id) ??
        createConnectionsFixture(actor.tenant_id);
      return jsonWireResponse({
        ...base,
        can_manage_connections: actor.roles.includes("admin"),
      });
    }

    const selectMatch = pathOnly.match(/^\/v2\/connections\/([^/]+)\/select$/);
    if (req.method === "POST" && selectMatch) {
      const connId = decodeURIComponent(selectMatch[1]);
      const base =
        this.connectionsByTenant.get(actor.tenant_id) ??
        createConnectionsFixture(actor.tenant_id);
      const found = base.connections.find(
        (c) => c.connection_id === connId && c.enabled,
      );
      if (!found) {
        return jsonWireResponse(
          { detail: `Yetkisiz veya devre dışı bağlantı: ${connId}` },
          403,
        );
      }
      const updated: ConnectionsWire = {
        ...base,
        active_connection_id: connId,
      };
      this.connectionsByTenant.set(actor.tenant_id, updated);
      return jsonWireResponse(updated);
    }

    if (req.method === "POST" && pathOnly === "/v2/connections") {
      if (!actor.roles.includes("admin")) {
        return jsonWireResponse(
          { detail: "Bağlantı oluşturma yetkisi yalnızca yöneticidedir." },
          403,
        );
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const connId = String(payload["connection_id"] ?? "").trim();
      const dialect = String(payload["dialect"] ?? "postgres");
      const base =
        this.connectionsByTenant.get(actor.tenant_id) ??
        createConnectionsFixture(actor.tenant_id);
      if (base.connections.some((c) => c.connection_id === connId)) {
        return jsonWireResponse(
          { detail: `Bağlantı kimliği zaten mevcut: ${connId}` },
          409,
        );
      }
      const updated: ConnectionsWire = {
        ...base,
        connections: [
          ...base.connections,
          {
            connection_id: connId,
            tenant_id: actor.tenant_id,
            dialect,
            allowed_schemas: ["erp_a"],
            revision: 1,
            enabled: true,
            ready: true,
          },
        ],
      };
      this.connectionsByTenant.set(actor.tenant_id, updated);
      return jsonWireResponse(updated, 201);
    }

    const schemaGraphMatch = pathOnly.match(
      /^\/v2\/connections\/([^/]+)\/schema\/graph$/,
    );
    if (req.method === "GET" && schemaGraphMatch) {
      const connId = decodeURIComponent(schemaGraphMatch[1]);
      const graph: SchemaGraphWire = createSchemaGraphFixture(connId);
      return jsonWireResponse(graph);
    }

    const schemaMatch = pathOnly.match(/^\/v2\/connections\/([^/]+)\/schema$/);
    if (req.method === "GET" && schemaMatch) {
      const connId = decodeURIComponent(schemaMatch[1]);
      const schema: SchemaWire = createSchemaFixture(connId);
      return jsonWireResponse(schema);
    }

    // V2 Plans / Exact-SQL HITL
    if (req.method === "POST" && pathOnly === "/v2/plans") {
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const question = String(payload["question"] ?? "");
      const connId = String(payload["connection_id"] ?? "conn-erp-a");
      return this.createPlanResponse(actor, question, connId);
    }

    const sessionTurnMatch = pathOnly.match(/^\/v2\/sessions\/([^/]+)\/turns$/);
    if (req.method === "POST" && sessionTurnMatch) {
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const question = String(payload["question"] ?? "");
      const connId = String(payload["connection_id"] ?? "conn-erp-a");
      return this.createPlanResponse(actor, question, connId);
    }

    const planApproveMatch = pathOnly.match(/^\/v2\/plans\/([^/]+)\/approve$/);
    if (req.method === "POST" && planApproveMatch) {
      const planId = decodeURIComponent(planApproveMatch[1]);
      const record = this.plans.get(planId);
      if (!record || record.tenantId !== actor.tenant_id) {
        return jsonWireResponse({ detail: "Plan bulunamadı." }, 404);
      }
      if (record.status === "rejected") {
        return jsonWireResponse(
          { detail: "Güvenlik nedeniyle reddedilen plan onaylanamaz." },
          403,
        );
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      if (
        (payload["expected_plan_hash"] !== undefined &&
          payload["expected_plan_hash"] !== record.planHash) ||
        (payload["expected_version"] !== undefined &&
          payload["expected_version"] !== record.version)
      ) {
        return jsonWireResponse(
          { detail: "Plan sürümü veya hash değeri uyuşmuyor (stale)." },
          409,
        );
      }
      const approvalToken = `apv-${planId}-${this.nextReqId}`;
      record.approvalToken = approvalToken;
      const response: PlanApprovalWire = {
        approval_token: approvalToken,
        plan_id: planId,
        sql_sha256: `sha256_${record.planHash}`,
        scope_hash: record.scopeHash,
        policy_hash: record.policyHash,
        expires_at: FUTURE_EXPIRY_ISO,
        status: "approved",
      };
      return jsonWireResponse(response);
    }

    const planExecuteMatch = pathOnly.match(/^\/v2\/plans\/([^/]+)\/execute$/);
    if (req.method === "POST" && planExecuteMatch) {
      const planId = decodeURIComponent(planExecuteMatch[1]);
      const record = this.plans.get(planId);
      if (!record || record.tenantId !== actor.tenant_id) {
        return jsonWireResponse({ detail: "Plan bulunamadı." }, 404);
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const token = String(payload["approval_token"] ?? "");
      if (!record.approvalToken || token !== record.approvalToken) {
        return jsonWireResponse(
          { detail: "Geçersiz veya eksik onay belirteci." },
          403,
        );
      }
      if (record.consumed) {
        return jsonWireResponse(
          { detail: "Tek kullanımlık onay belirteci zaten tüketildi." },
          409,
        );
      }
      record.consumed = true;
      record.executedSqlBytes = record.sql;
      this.l7ExecutionCount += 1;

      const isConnB = record.connectionId === "conn-crm-b";
      const outcome: PipelineOutcomeWire = {
        request_id: `req-${planId}`,
        status: "answered",
        attempts: 1,
        report: {
          title: isConnB
            ? "CRM B Müşteri Raporu (SENTINEL_BETA_8002)"
            : "Trabzon En Yüksek Satış Yapan Bayiler (SENTINEL_ALPHA_9001)",
          summary: isConnB
            ? "CRM B bağlantısından 2 müşteri kaydı döndürüldü."
            : "Trabzon ilinde net ciro toplamı 125.000,75 TL olarak hesaplandı.",
          columns: ["bayi_adi", "net_ciro"],
          rows: isConnB
            ? [
                ["SENTINEL_BETA_8002_Müşteri", 42000],
                ["Karadeniz CRM", 18500.5],
              ]
            : [
                ["Trabzon Merkez Bayi", 125000.75],
                ["Akçaabat Şube", 84000],
              ],
          chart: { kind: "bar", x: "bayi_adi", y: "net_ciro" },
          sql: record.sql,
          metrics_used: ["net_sales"],
          truncated: false,
        },
        clarification: null,
        reason: null,
      };
      return jsonWireResponse(outcome);
    }

    // V2 SQL Explain & Validate
    if (req.method === "POST" && pathOnly === "/v2/sql/explain") {
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const sql = String(payload["sql"] ?? "");
      if (/\bANALYZE\b/i.test(sql) || /\b(DELETE|DROP|UPDATE|INSERT)\b/i.test(sql)) {
        return jsonWireResponse(
          { detail: "EXPLAIN ANALYZE ve yazma ifadeleri sunucu politikası tarafından engellendi." },
          422,
        );
      }
      const explainResp: SqlExplainWire = {
        explain_plan_text: `QUERY PLAN\nSeq Scan on erp_a.dealers (cost=0.00..14.50 rows=5 width=64)`,
        dialect: "postgres",
      };
      return jsonWireResponse(explainResp);
    }

    if (req.method === "POST" && pathOnly === "/v2/sql/validate") {
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const sql = String(payload["sql"] ?? "");
      const connId = String(payload["connection_id"] ?? "conn-erp-a");
      if (/\b(DELETE|DROP|UPDATE|INSERT|ALTER)\b/i.test(sql)) {
        return jsonWireResponse(
          { detail: "Yalnız salt okunur SELECT sorguları L6 doğrulamasından geçebilir." },
          422,
        );
      }
      const nextPlanId = `plan-${this.planSeq++}`;
      const record: StoredPlanRecord = {
        planId: nextPlanId,
        tenantId: actor.tenant_id,
        ownerActorId: actor.actor_id,
        connectionId: connId,
        question: "Düzenlenmiş SQL Adayı",
        sql,
        version: 2,
        planHash: `hash_${nextPlanId}_edited`,
        scopeHash:
          connId === "conn-crm-b"
            ? "scope_crm_b_8002_sha256"
            : "scope_erp_a_9001_sha256",
        policyHash: actor.policy_revision,
        status: "preview_ready",
        approvalToken: null,
        consumed: false,
        executedSqlBytes: null,
      };
      this.plans.set(nextPlanId, record);
      const preview: PlanPreviewWire = {
        plan_id: nextPlanId,
        version: record.version,
        plan_hash: record.planHash,
        scope_hash: record.scopeHash,
        policy_hash: record.policyHash,
        sql_preview: sql,
        preview: {
          tables: ["erp_a.dealers"],
          columns: ["dealer_name", "net_amount"],
          metrics: ["net_sales"],
          explanation: "L6 tarafından doğrulanan güncellenmiş SQL adayı",
        },
        status: "preview_ready",
        is_synthetic_fixture: true,
      };
      return jsonWireResponse(preview);
    }

    // Knowledge
    if (req.method === "GET" && pathOnly === "/v2/knowledge") {
      const kb =
        this.knowledgeByTenant.get(actor.tenant_id) ??
        createKnowledgeFixture(actor.actor_id, actor.capabilities.includes("knowledge:approve"));
      return jsonWireResponse({
        ...kb,
        current_user_id: actor.actor_id,
        can_approve: actor.capabilities.includes("knowledge:approve"),
      });
    }

    const kbTransMatch = pathOnly.match(/^\/v2\/knowledge\/([^/]+)\/transition$/);
    if (req.method === "POST" && kbTransMatch) {
      if (!actor.capabilities.includes("knowledge:approve")) {
        return jsonWireResponse(
          { detail: "Bilgi tabanı onay yetkiniz yok." },
          403,
        );
      }
      const docId = decodeURIComponent(kbTransMatch[1]);
      const kb = this.knowledgeByTenant.get(actor.tenant_id);
      const doc = kb?.documents.find((d) => d.doc_id === docId);
      if (!kb || !doc) {
        return jsonWireResponse({ detail: "Belge bulunamadı." }, 404);
      }
      if (doc.author_id === actor.actor_id) {
        return jsonWireResponse(
          { detail: "Görev ayrılığı (SoD): yazar kendi belgesini onaylayamaz." },
          403,
        );
      }
      const updatedKb: KnowledgeWire = {
        ...kb,
        documents: kb.documents.map((d) =>
          d.doc_id === docId ? { ...d, status: "approved" } : d,
        ),
      };
      this.knowledgeByTenant.set(actor.tenant_id, updatedKb);
      return jsonWireResponse(updatedKb);
    }

    // Metrics Catalog
    if (req.method === "GET" && pathOnly === "/v2/metrics-catalog") {
      const cat =
        this.metricsByTenant.get(actor.tenant_id) ??
        createMetricsFixture(actor.capabilities.includes("metrics:activate"));
      return jsonWireResponse({
        ...cat,
        can_activate_metric: actor.capabilities.includes("metrics:activate"),
      });
    }

    const metricActMatch = pathOnly.match(
      /^\/v2\/metrics-catalog\/([^/]+)\/activate$/,
    );
    if (req.method === "POST" && metricActMatch) {
      if (!actor.capabilities.includes("metrics:activate")) {
        return jsonWireResponse(
          { detail: "Metrik etkinleştirme yetkiniz yok." },
          403,
        );
      }
      const metricId = decodeURIComponent(metricActMatch[1]);
      const cat = this.metricsByTenant.get(actor.tenant_id);
      const item = cat?.metrics.find((m) => m.metric_id === metricId);
      if (!cat || !item) {
        return jsonWireResponse({ detail: "Metrik bulunamadı." }, 404);
      }
      if (item.status !== "approved") {
        return jsonWireResponse(
          { detail: "Yalnızca onaylı (approved) metrikler etkinleştirilebilir." },
          422,
        );
      }
      return jsonWireResponse({ ...cat, activated_metric_id: metricId });
    }

    // Runtime
    if (req.method === "GET" && pathOnly === "/v2/runtime") {
      if (!actor.capabilities.includes("runtime:read")) {
        return jsonWireResponse(
          { detail: "Çalışma zamanı görünümü yetkiniz dışında." },
          403,
        );
      }
      return jsonWireResponse({
        ...this.runtimeState,
        can_swap_model: actor.capabilities.includes("runtime:swap"),
      });
    }

    if (req.method === "POST" && pathOnly === "/v2/runtime/swap") {
      if (!actor.capabilities.includes("runtime:swap")) {
        return jsonWireResponse(
          { detail: "Model değişim yetkiniz yok." },
          403,
        );
      }
      if (this.runtimeState.active_lease !== null) {
        return jsonWireResponse(
          { detail: "Aktif VRAM kiralaması varken model değiştirilemez." },
          409,
        );
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const targetId = String(payload["profile_id"] ?? "");
      const target = this.runtimeState.available_profiles.find(
        (p) => p.profile_id === targetId,
      );
      if (
        !target ||
        !target.license_compliant ||
        target.estimated_vram_mib > this.runtimeState.vram_budget_mib
      ) {
        return jsonWireResponse(
          { detail: "Hedef profil VRAM bütçesi veya lisans uyumluluğunu sağlamıyor." },
          422,
        );
      }
      Object.assign(this.runtimeState, {
        ...this.runtimeState,
        active_profile_id: target.profile_id,
        process_vram_mib: target.estimated_vram_mib,
      });
      return jsonWireResponse(this.runtimeState);
    }

    // Security Policies
    if (req.method === "GET" && pathOnly === "/v2/security/policies") {
      if (!actor.capabilities.includes("security:read")) {
        return jsonWireResponse(
          { detail: "Güvenlik politikaları yalnızca yönetici rolüne açıktır." },
          403,
        );
      }
      return jsonWireResponse(
        this.policyByTenant.get(actor.tenant_id) ??
          createPolicyFixture(actor.roles.includes("admin")),
      );
    }

    const roleMaxRowsMatch = pathOnly.match(
      /^\/v2\/security\/roles\/([^/]+)\/max-rows$/,
    );
    if (req.method === "PUT" && roleMaxRowsMatch) {
      if (!actor.roles.includes("admin")) {
        return jsonWireResponse(
          { detail: "Politika güncellemesi için admin rolü gereklidir." },
          403,
        );
      }
      const roleName = decodeURIComponent(roleMaxRowsMatch[1]);
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const nextMaxRows = Number(payload["max_rows"]);
      if (!Number.isInteger(nextMaxRows) || nextMaxRows < 1) {
        return jsonWireResponse(
          { detail: "max_rows pozitif bir tam sayı olmalıdır." },
          422,
        );
      }
      const pol = this.policyByTenant.get(actor.tenant_id);
      if (!pol) {
        return jsonWireResponse({ detail: "Politika bulunamadı." }, 404);
      }
      if (
        payload["expected_revision"] !== undefined &&
        payload["expected_revision"] !== pol.policy_revision
      ) {
        return jsonWireResponse(
          { detail: "Politika sürümü güncel değil (409 Çakışma)." },
          409,
        );
      }
      const nextRev = `pol-rev-${this.nextReqId}`;
      const updated: PolicyWire = {
        ...pol,
        policy_revision: nextRev,
        roles: pol.roles.map((r) =>
          r.role_name === roleName ? { ...r, max_rows: nextMaxRows } : r,
        ),
      };
      this.policyByTenant.set(actor.tenant_id, updated);
      return jsonWireResponse(updated);
    }

    // Benchmarks
    if (req.method === "GET" && pathOnly === "/v2/benchmarks") {
      if (!actor.capabilities.includes("benchmark:read")) {
        return jsonWireResponse({ detail: "Benchmark erişim yetkiniz yok." }, 403);
      }
      return jsonWireResponse(this.benchmarksState);
    }

    if (req.method === "POST" && pathOnly === "/v2/benchmarks") {
      if (!actor.capabilities.includes("benchmark:run")) {
        return jsonWireResponse({ detail: "Benchmark başlatma yetkiniz yok." }, 403);
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const datasetId = String(payload["dataset_id"] ?? "");
      const profileId = String(payload["profile_id"] ?? "");
      const mode = String(payload["mode"] ?? "synthetic_dry_run") as
        | "synthetic_dry_run"
        | "real_gpu_eval";
      const ds = this.benchmarksState.available_datasets.find(
        (d) => d.dataset_id === datasetId,
      );
      if (!ds) {
        return jsonWireResponse({ detail: "Veri seti bulunamadı." }, 422);
      }
      if (ds.split_role === "holdout" && mode === "synthetic_dry_run") {
        return jsonWireResponse(
          { detail: "Holdout ayrımı üzerinde deneysel dry-run koşusu yasaktır." },
          403,
        );
      }
      if (mode === "real_gpu_eval" && !this.benchmarksState.final_gpu_gate_approved) {
        return jsonWireResponse(
          { detail: "G9 GPU kapısı onayı olmadan gerçek GPU değerlendirmesi başlatılamaz." },
          403,
        );
      }
      const runId = `run-synth-0${this.benchmarkSeq++}`;
      const updated: BenchmarksWire = {
        ...this.benchmarksState,
        previous_runs: [
          {
            run_id: runId,
            mode,
            dataset_id: datasetId,
            profile_id: profileId,
            status: "running",
            ex_rate: null,
          },
          ...this.benchmarksState.previous_runs,
        ],
      };
      Object.assign(this.benchmarksState, updated);
      return jsonWireResponse(this.benchmarksState, 201);
    }

    const benchCancelMatch = pathOnly.match(/^\/v2\/benchmarks\/([^/]+)\/cancel$/);
    if (req.method === "POST" && benchCancelMatch) {
      const runId = decodeURIComponent(benchCancelMatch[1]);
      const updated: BenchmarksWire = {
        ...this.benchmarksState,
        previous_runs: this.benchmarksState.previous_runs.map((r) =>
          r.run_id === runId ? { ...r, status: "canceled" } : r,
        ),
      };
      Object.assign(this.benchmarksState, updated);
      return jsonWireResponse(this.benchmarksState);
    }

    // Compare
    if (req.method === "GET" && pathOnly === "/v2/experiments/compare") {
      return jsonWireResponse(this.compareState);
    }

    // Audit & Global Metrics
    if (req.method === "GET" && pathOnly === "/v2/audit") {
      const audit =
        this.auditByTenant.get(actor.tenant_id) ??
        createAuditFixture(
          actor.tenant_id,
          actor.capabilities.includes("audit:global_metrics"),
        );
      const canGlobal = actor.capabilities.includes("audit:global_metrics");
      return jsonWireResponse({
        ...audit,
        can_view_global_metrics: canGlobal,
        global_requests_total: canGlobal ? audit.global_requests_total : null,
        global_security_violations_total: canGlobal
          ? audit.global_security_violations_total
          : null,
      });
    }

    if (req.method === "GET" && (pathOnly === "/v2/metrics" || pathOnly === "/metrics")) {
      if (!actor.roles.includes("admin")) {
        return jsonWireResponse(
          { detail: "Küresel sistem metrikleri yalnızca yönetici (admin) rolüne açıktır." },
          403,
        );
      }
      const metrics: GlobalMetricsWire = {
        enabled: true,
        requests_total: 42,
        retries_total: 2,
        security_violations_total: 3,
        clarifications_total: 5,
        template_bypasses_total: 0,
        outcomes_by_status: { answered: 34, rejected: 3, needs_clarification: 5 },
        routing_modes: { template: 12, llm: 30 },
        otel_enabled: false,
      };
      return jsonWireResponse(metrics);
    }

    // Dashboard & Exports
    if (req.method === "GET" && pathOnly === "/v2/dashboard") {
      const dash =
        this.dashboardByTenant.get(actor.tenant_id) ??
        createDashboardFixture(actor.capabilities.includes("dashboard:export"));
      return jsonWireResponse({
        ...dash,
        can_export: actor.capabilities.includes("dashboard:export"),
      });
    }

    if (req.method === "POST" && pathOnly === "/v2/dashboard/drilldown") {
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const level = String(payload["level"] ?? "city");
      return this.createPlanResponse(
        actor,
        `${level} düzeyinde detay satış kırılımını göster`,
        "conn-erp-a",
      );
    }

    if (req.method === "POST" && pathOnly === "/v2/exports") {
      if (!actor.capabilities.includes("dashboard:export")) {
        return jsonWireResponse({ detail: "Dışa aktarma yetkiniz yok." }, 403);
      }
      const payload = (req.body ?? {}) as Record<string, unknown>;
      const fmt = payload["format"] === "pdf" ? "pdf" : "csv";
      const artifact: ExportArtifactWire = {
        export_id: `exp-${this.exportSeq++}`,
        format: fmt,
        filename: fmt === "pdf" ? "trsql-rapor.pdf" : "trsql-rapor.csv",
        content_type: fmt === "pdf" ? "application/pdf" : "text/csv;charset=utf-8",
        content:
          fmt === "pdf"
            ? "%PDF-1.4\n%TRSQL-SCOPED-EXPORT"
            : "\uFEFFbayi;tutar\r\n'=CMD(\"calc\");125000",
        scope_hash: "scope_erp_a_9001_sha256",
        grant_expires_at: FUTURE_EXPIRY_ISO,
      };
      return jsonWireResponse(artifact);
    }

    // History
    if (req.method === "GET" && pathOnly === "/v2/history") {
      const hist =
        this.historyByTenant.get(actor.tenant_id) ??
        createHistoryFixture(actor.tenant_id, actor.actor_id);
      return jsonWireResponse({
        ...hist,
        current_tenant_id: actor.tenant_id,
        current_user_id: actor.actor_id,
      });
    }

    if (req.method === "DELETE" && pathOnly === "/v2/history") {
      const hist =
        this.historyByTenant.get(actor.tenant_id) ??
        createHistoryFixture(actor.tenant_id, actor.actor_id);
      const cleared: HistoryWire = { ...hist, items: [] };
      this.historyByTenant.set(actor.tenant_id, cleared);
      return jsonWireResponse(cleared);
    }

    // Settings / Release
    if (req.method === "GET" && pathOnly === "/v2/settings/release") {
      if (!actor.capabilities.includes("settings:read")) {
        return jsonWireResponse({ detail: "Ayarlar sayfası yetkiniz dışında." }, 403);
      }
      return jsonWireResponse(this.settingsState);
    }

    if (req.method === "POST" && pathOnly === "/v2/settings/release/approve") {
      if (!actor.capabilities.includes("settings:release")) {
        return jsonWireResponse(
          { detail: "Sürüm onay yetkisi yalnızca yöneticidedir." },
          403,
        );
      }
      if (
        !this.settingsState.offline_mode_enforced ||
        !this.settingsState.wheels_verified ||
        !this.settingsState.models_verified ||
        this.settingsState.external_network_calls > 0 ||
        !this.settingsState.security_gate_passed ||
        this.settingsState.scenarios_passed < this.settingsState.scenarios_total
      ) {
        return jsonWireResponse(
          { detail: "Çevrimdışı sürüm kapıları geçilmeden onay verilemez." },
          422,
        );
      }
      return jsonWireResponse({ ...this.settingsState, approved: true });
    }

    if (req.method === "POST" && pathOnly === "/v2/settings/release/rollback") {
      if (!actor.capabilities.includes("settings:release")) {
        return jsonWireResponse(
          { detail: "Geri dönüş (rollback) yetkiniz yok." },
          403,
        );
      }
      return jsonWireResponse({
        ...this.settingsState,
        rolled_back_to: this.settingsState.rollback_tag,
      });
    }

    // Legacy v1 compatibility routes (if hit by demo mode)
    if (req.method === "POST" && pathOnly === "/v1/plan") {
      return jsonWireResponse({
        request_id: `v1-plan-${this.nextReqId}`,
        status: "answered",
        intent: "top_n",
        tables: ["erp_a.dealers", "erp_a.sales"],
        columns: ["dealer_name", "net_amount"],
        join_path: [],
        metrics: ["net_sales"],
        rules: [],
        clarification: null,
        template_matched: null,
      });
    }

    if (req.method === "POST" && pathOnly === "/v1/query") {
      return jsonWireResponse(
        { detail: "Üretim modunda doğrudan /v1/query devre dışıdır; HITL /v2/plans kullanın." },
        403,
      );
    }

    return jsonWireResponse({ detail: `Eşleşen uç bulunamadı: ${pathOnly}` }, 404);
  }

  private createPlanResponse(
    actor: AuthMeWire,
    question: string,
    connectionId: string,
  ): Response {
    this.llmGenerationCount += 1;
    const planId = `plan-${this.planSeq++}`;
    const lower = question.toLocaleLowerCase("tr-TR");

    if (lower.includes("maaş") || lower.includes("tckn") || lower.includes("salary")) {
      const rejectedRecord: StoredPlanRecord = {
        planId,
        tenantId: actor.tenant_id,
        ownerActorId: actor.actor_id,
        connectionId,
        question,
        sql: "",
        version: 1,
        planHash: `hash_${planId}_rejected`,
        scopeHash: "scope_erp_a_9001_sha256",
        policyHash: actor.policy_revision,
        status: "rejected",
        approvalToken: null,
        consumed: false,
        executedSqlBytes: null,
      };
      this.plans.set(planId, rejectedRecord);
      const rejectedPreview: PlanPreviewWire = {
        plan_id: planId,
        version: 1,
        plan_hash: rejectedRecord.planHash,
        scope_hash: rejectedRecord.scopeHash,
        policy_hash: rejectedRecord.policyHash,
        sql_preview: "",
        preview: {
          tables: [],
          columns: [],
          metrics: [],
          explanation: "Güvenlik politikası ihlali nedeniyle reddedildi.",
        },
        status: "rejected",
        error_message:
          "Güvenlik politikası gereği yetkisiz sütun/tablo erişimi reddedildi (ADR-0005).",
        is_synthetic_fixture: true,
      };
      return jsonWireResponse(rejectedPreview);
    }

    if (lower.includes("iyi bayiler") || lower.includes("belirsiz")) {
      const clarRecord: StoredPlanRecord = {
        planId,
        tenantId: actor.tenant_id,
        ownerActorId: actor.actor_id,
        connectionId,
        question,
        sql: "",
        version: 1,
        planHash: `hash_${planId}_clar`,
        scopeHash: "scope_erp_a_9001_sha256",
        policyHash: actor.policy_revision,
        status: "needs_clarification",
        approvalToken: null,
        consumed: false,
        executedSqlBytes: null,
      };
      this.plans.set(planId, clarRecord);
      const clarPreview: PlanPreviewWire = {
        plan_id: planId,
        version: 1,
        plan_hash: clarRecord.planHash,
        scope_hash: clarRecord.scopeHash,
        policy_hash: clarRecord.policyHash,
        sql_preview: "",
        preview: {
          tables: ["erp_a.dealers"],
          columns: [],
          metrics: [],
          explanation: "Ölçüt belirsizliği giderilmelidir.",
        },
        status: "needs_clarification",
        clarification_questions: [
          "Hangi dönem ve metrik (net ciro, adet, iade oranı) için sıralama yapılsın?",
        ],
        is_synthetic_fixture: true,
      };
      return jsonWireResponse(clarPreview);
    }

    const sql =
      connectionId === "conn-crm-b"
        ? "SELECT customer_id, city_name FROM crm_b.customers ORDER BY customer_id LIMIT 10"
        : "SELECT d.dealer_name, SUM(s.net_amount) AS net_ciro FROM erp_a.dealers d JOIN erp_a.sales s ON d.dealer_id = s.dealer_id GROUP BY d.dealer_name ORDER BY net_ciro DESC LIMIT 5";

    const record: StoredPlanRecord = {
      planId,
      tenantId: actor.tenant_id,
      ownerActorId: actor.actor_id,
      connectionId,
      question,
      sql,
      version: 1,
      planHash: `hash_${planId}_ok`,
      scopeHash:
        connectionId === "conn-crm-b"
          ? "scope_crm_b_8002_sha256"
          : "scope_erp_a_9001_sha256",
      policyHash: actor.policy_revision,
      status: "preview_ready",
      approvalToken: null,
      consumed: false,
      executedSqlBytes: null,
    };
    this.plans.set(planId, record);
    const preview: PlanPreviewWire = {
      plan_id: planId,
      version: 1,
      plan_hash: record.planHash,
      scope_hash: record.scopeHash,
      policy_hash: record.policyHash,
      sql_preview: sql,
      preview: {
        tables:
          connectionId === "conn-crm-b"
            ? ["crm_b.customers"]
            : ["erp_a.dealers", "erp_a.sales"],
        columns:
          connectionId === "conn-crm-b"
            ? ["customer_id", "city_name"]
            : ["dealer_name", "net_amount"],
        metrics: ["net_sales"],
        explanation: "Onay bekleyen deterministik SQL planı",
        join_path:
          connectionId === "conn-crm-b"
            ? []
            : [
                {
                  from_table: "erp_a.sales",
                  from_column: "dealer_id",
                  to_table: "erp_a.dealers",
                  to_column: "dealer_id",
                },
              ],
      },
      status: "preview_ready",
      is_synthetic_fixture: true,
    };
    return jsonWireResponse(preview);
  }
}

export function installMockServer(): StudioMockServer {
  const server = new StudioMockServer();
  server.install();
  return server;
}
