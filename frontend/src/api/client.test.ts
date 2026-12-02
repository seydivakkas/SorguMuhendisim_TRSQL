import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  TrsqlApiError,
  approvePlanV2,
  createExportV2,
  createPlanV2,
  executePlanV2,
  explainSqlV2,
  extractHealthViewFromError,
  extractReadinessFromError,
  fetchAuditV2,
  fetchAuthMe,
  fetchComparisonV2,
  fetchConnectionsV2,
  fetchDashboardV2,
  fetchHealth,
  fetchHistoryV2,
  fetchReady,
  fetchReadyDetails,
  fetchReadyWithStatus,
  fetchReleaseSettingsV2,
  fetchRuntimeV2,
  fetchSchemaGraphV2,
  fetchSchemaV2,
  fetchSecurityPoliciesV2,
  submitQuery,
} from "./client";

function mockJsonResponse(
  payload: unknown,
  status = 200,
  headers?: Record<string, string>,
): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? "OK" : "Error",
    headers: headers
      ? ({
          get: (key: string) => {
            const match = Object.keys(headers).find(
              (k) => k.toLowerCase() === key.toLowerCase(),
            );
            return match ? headers[match] : null;
          },
        } as unknown as Headers)
      : undefined,
    json: async () => payload,
  } as Response;
}

describe("api/client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("handles minimal Response mocks without headers or text and maps error statuses", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockJsonResponse({ detail: "Yetkisiz" }, 403))
      .mockResolvedValueOnce(
        mockJsonResponse(
          { detail: "Sürüm çakışması", reason_code: "VERSION_CONFLICT", request_id: "req-409" },
          409,
        ),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ detail: "Çok büyük" }, 413),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ detail: "Çok fazla istek" }, 429, { "Retry-After": "15" }),
      );
    vi.stubGlobal("fetch", fetchMock);

    await expect(fetchHealth("/api")).rejects.toMatchObject({
      name: "TrsqlApiError",
      status: 403,
      statusCode: 403,
      code: "FORBIDDEN",
    });

    await expect(fetchHealth("/api")).rejects.toMatchObject({
      status: 409,
      code: "VERSION_CONFLICT",
      requestId: "req-409",
    });

    await expect(fetchHealth("/api")).rejects.toMatchObject({
      status: 413,
      code: "PAYLOAD_TOO_LARGE",
    });

    await expect(fetchHealth("/api")).rejects.toMatchObject({
      status: 429,
      code: "RATE_LIMITED",
      retryAfterSeconds: 15,
    });
  });

  it("preserves structured 503 readiness and /ready/details payloads", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockJsonResponse({ status: "not_ready", ready: false }, 503),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ status: "not_ready", ready: false }, 503),
      )
      .mockResolvedValueOnce(
        mockJsonResponse(
          {
            status: "unavailable",
            ready: false,
            checked_at: "2026-12-01T10:00:00Z",
            components: [
              { name: "database", status: "unavailable", message: "Bağlantı yok" },
            ],
            queue_depth: null,
            active_model_profile: null,
            database_status: "unavailable",
          },
          503,
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    try {
      await fetchReady("/api");
      expect.unreachable("Should throw TrsqlApiError on 503");
    } catch (err) {
      expect(err).toBeInstanceOf(TrsqlApiError);
      expect(extractReadinessFromError(err)).toEqual({
        status: "not_ready",
        ready: false,
      });
    }

    const readyWithStatus = await fetchReadyWithStatus("/api");
    expect(readyWithStatus).toEqual({
      httpStatus: 503,
      readiness: { status: "not_ready", ready: false },
    });

    try {
      await fetchReadyDetails("/api", "tok-admin");
      expect.unreachable("Should throw TrsqlApiError on 503");
    } catch (err) {
      const healthView = extractHealthViewFromError(err);
      expect(healthView).not.toBeNull();
      expect(healthView?.ready).toBe(false);
      expect(healthView?.queueDepth).toBeNull();
      expect(healthView?.activeModelProfile).toBeNull();
      expect(healthView?.components[0].message).toBe("Bağlantı yok");
    }
  });

  it("validates DTO shapes at runtime and rejects malformed ResultReport row widths", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockJsonResponse({
          request_id: "req-bad",
          status: "answered",
          attempts: 1,
          report: {
            title: "Bozuk",
            summary: "Özet",
            columns: ["a", "b"],
            rows: [["only-one"]],
            chart: { kind: "table" },
            sql: "SELECT 1",
            metrics_used: [],
            truncated: false,
          },
          clarification: null,
          reason: null,
        }),
      )
      .mockResolvedValueOnce(mockJsonResponse({ actor_id: 123 }, 200));
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      submitQuery("/api", "tok-1", { question: "test", connection_id: "demo" }),
    ).rejects.toMatchObject({
      code: "INVALID_RESPONSE_SHAPE",
    });

    await expect(fetchAuthMe("/api", "tok-1")).rejects.toMatchObject({
      code: "INVALID_RESPONSE_SHAPE",
    });
  });

  it("never auto-retries interrupted mutations and flags isUnknownOutcome=true", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      executePlanV2("/api", "tok-1", "plan-1", { approvalToken: "app-1" }),
    ).rejects.toMatchObject({
      name: "TrsqlApiError",
      statusCode: null,
      code: "UNKNOWN_MUTATION_OUTCOME",
      isUnknownOutcome: true,
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("propagates AbortError directly without wrapping", async () => {
    const abortErr = new DOMException("The operation was aborted", "AbortError");
    const fetchMock = vi.fn().mockRejectedValue(abortErr);
    vi.stubGlobal("fetch", fetchMock);

    const controller = new AbortController();
    await expect(fetchHealth("/api", controller.signal)).rejects.toBe(abortErr);
  });

  it("maps snake_case wire DTOs to camelCase across V2 endpoints", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/v2/auth/me")) {
        return mockJsonResponse({
          actor_id: "admin-a",
          tenant_id: "tenant-a",
          roles: ["admin"],
          capabilities: ["security:manage"],
          policy_revision: "pol-1",
          session_expires_at: null,
        });
      }
      if (url.endsWith("/v2/plans")) {
        return mockJsonResponse({
          plan_id: "plan-1",
          version: 1,
          plan_hash: "a".repeat(64),
          scope_hash: "b".repeat(64),
          policy_hash: "c".repeat(64),
          sql_preview: null,
          preview: {
            tables: ["dealers"],
            columns: ["name"],
            metrics: [],
            explanation: "Netleştirme gerekiyor",
          },
          status: "needs_clarification",
          clarification_questions: ["Hangi dönem?"],
        });
      }
      if (url.endsWith("/v2/plans/plan-1/approve")) {
        return mockJsonResponse({
          approval_token: "app-tok-1",
          plan_id: "plan-1",
          sql_sha256: "d".repeat(64),
          scope_hash: "b".repeat(64),
          policy_hash: "c".repeat(64),
          expires_at: "2026-12-01T12:00:00Z",
          status: "approved",
        });
      }
      if (url.endsWith("/v2/connections")) {
        return mockJsonResponse({
          active_connection_id: "conn-erp-a",
          connections: [
            {
              connection_id: "conn-erp-a",
              dialect: "postgres",
              allowed_schemas: ["erp_a"],
              revision: 2,
              enabled: true,
              ready: true,
            },
          ],
          can_manage_connections: true,
        });
      }
      if (url.endsWith("/v2/connections/conn-erp-a/schema")) {
        return mockJsonResponse({
          connection_id: "conn-erp-a",
          schema_hash: "e".repeat(64),
          scope_hash: "b".repeat(64),
          snapshot_revision: "rev-2",
          entries: [
            {
              qualified_table: "erp_a.dealers",
              column_name: "city",
              data_type: "text",
              nullable: false,
              is_primary_key: false,
              canonical_terms: ["şehir"],
              description: "Bayi ili",
            },
          ],
        });
      }
      if (url.endsWith("/v2/connections/conn-erp-a/schema/graph")) {
        return mockJsonResponse({
          connection_id: "conn-erp-a",
          scope_hash: "b".repeat(64),
          nodes: [
            {
              qualified_name: "erp_a.dealers",
              table_name: "dealers",
              columns: [{ name: "dealer_id", data_type: "int", is_primary_key: true }],
            },
          ],
          edges: [],
        });
      }
      if (url.endsWith("/v2/sql/explain")) {
        return mockJsonResponse({
          connection_id: "conn-erp-a",
          dialect: "postgres",
          plan_text: "Seq Scan on erp_a.dealers",
          status: "ok",
        });
      }
      if (url.endsWith("/v2/runtime")) {
        return mockJsonResponse({
          active_profile_id: "qwen2.5-coder-7b-q4",
          available_profiles: [
            {
              profile_id: "qwen2.5-coder-7b-q4",
              display_name: "Qwen 7B Q4",
              estimated_vram_mib: 5120,
              license_compliant: true,
            },
          ],
          vram_budget_mib: 8192,
          process_vram_mib: null,
          device_vram_mib: null,
          queue_depth: 0,
          active_lease: null,
          can_swap_model: true,
        });
      }
      if (url.endsWith("/v2/security/policies")) {
        return mockJsonResponse({
          is_admin: true,
          server_authoritative_notice: "Sunucu yetkili politika kaynağı",
          roles: [
            {
              role_name: "analyst",
              allowed_tables: ["erp_a.dealers"],
              denied_columns: ["salary"],
              max_rows: 100,
            },
          ],
          paired_scenarios: [],
        });
      }
      if (url.endsWith("/v2/experiments/compare")) {
        return mockJsonResponse({
          baseline: {
            run_id: "run-1",
            label: "Base",
            dataset_name: "dev",
            sample_size: 50,
            split_scope: "pilot",
            ex_rate: 0.7,
            ex_denominator: 50,
            ci_low: 0.56,
            ci_high: 0.82,
            p95_latency_ms: 420,
            git_sha: "abc1234",
            split_hash: "split-1",
            sample_id_hash: "samp-1",
            metric_version: "v1",
            evaluator_version: "e1",
            is_dirty: false,
            paired: true,
          },
          candidate: {
            run_id: "run-2",
            label: "Cand",
            dataset_name: "dev",
            sample_size: 50,
            split_scope: "pilot",
            ex_rate: 0.8,
            ex_denominator: 50,
            ci_low: 0.67,
            ci_high: 0.9,
            p95_latency_ms: 390,
            git_sha: "def5678",
            split_hash: "split-1",
            sample_id_hash: "samp-1",
            metric_version: "v1",
            evaluator_version: "e1",
            is_dirty: false,
            paired: true,
          },
        });
      }
      if (url.endsWith("/v2/audit")) {
        return mockJsonResponse({
          current_tenant_id: "tenant-a",
          can_view_global_metrics: true,
          global_requests_total: 42,
          global_security_violations_total: 0,
          events: [],
        });
      }
      if (url.endsWith("/v2/dashboard")) {
        return mockJsonResponse({
          dashboard_id: "dash-1",
          title: "Satış Özeti",
          version: 1,
          plan_hash: "a".repeat(64),
          schema_hash: "e".repeat(64),
          kpis: [],
          widgets: [],
          can_export: true,
        });
      }
      if (url.endsWith("/v2/exports")) {
        return mockJsonResponse({
          grant_id: "exp-1",
          export_format: "csv",
          filename: "rapor.csv",
          media_type: "text/csv",
          row_count: 1,
          truncated: false,
          scope_hash: "b".repeat(64),
          grant_expires_at: "2026-12-01T12:00:00Z",
          content_base64: "YWJj",
        });
      }
      if (url.endsWith("/v2/history")) {
        return mockJsonResponse({
          current_tenant_id: "tenant-a",
          current_user_id: "admin-a",
          session_active: true,
          role_revoked: false,
          items: [],
        });
      }
      if (url.endsWith("/v2/settings/release")) {
        return mockJsonResponse({
          release_id: "rel-1",
          version: "2.0.0",
          offline_mode_enforced: true,
          wheels_verified: true,
          models_verified: true,
          external_network_calls: 0,
          security_gate_passed: true,
          scenarios_passed: 20,
          scenarios_total: 20,
          rollback_tag: "v1.9.0",
          high_contrast_enabled: false,
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    const auth = await fetchAuthMe("/api", "tok");
    expect(auth.actorId).toBe("admin-a");

    const plan = await createPlanV2("/api", "tok", {
      question: "Bayiler",
      connectionId: "conn-erp-a",
    });
    expect(plan.sqlPreview).toBe("");
    expect(plan.clarificationQuestions).toEqual(["Hangi dönem?"]);

    const approval = await approvePlanV2("/api", "tok", "plan-1", {
      expectedVersion: 1,
      expectedPlanHash: "a".repeat(64),
      expectedScopeHash: "b".repeat(64),
    });
    expect(approval.approvalToken).toBe("app-tok-1");

    const conns = await fetchConnectionsV2("/api", "tok");
    expect(conns.activeConnectionId).toBe("conn-erp-a");

    const schema = await fetchSchemaV2("/api", "tok", "conn-erp-a");
    expect(schema.snapshotRevision).toBe("rev-2");

    const graph = await fetchSchemaGraphV2("/api", "tok", "conn-erp-a");
    expect(graph.nodes[0].qualifiedName).toBe("erp_a.dealers");

    const explain = await explainSqlV2("/api", "tok", {
      connectionId: "conn-erp-a",
      sql: "SELECT 1",
    });
    expect(explain.explainPlanText).toBe("Seq Scan on erp_a.dealers");
    expect(explain.isReadOnly).toBe(true);

    const runtime = await fetchRuntimeV2("/api", "tok");
    expect(runtime.processVramMib).toBeNull();
    expect(runtime.queueDepth).toBe(0);

    const policy = await fetchSecurityPoliciesV2("/api", "tok");
    expect(policy.roles[0].maxRows).toBe(100);

    const compare = await fetchComparisonV2("/api", "tok");
    expect(compare.baseline.splitHash).toBe("split-1");

    const audit = await fetchAuditV2("/api", "tok");
    expect(audit.globalRequestsTotal).toBe(42);

    const dash = await fetchDashboardV2("/api", "tok");
    expect(dash.canExport).toBe(true);

    const exp = await createExportV2("/api", "tok", {
      reportRef: "rep-1",
      format: "csv",
    });
    expect(exp.exportId).toBe("exp-1");
    expect(exp.inlineContent).toBe("YWJj");

    const hist = await fetchHistoryV2("/api", "tok");
    expect(hist.sessionActive).toBe(true);

    const settings = await fetchReleaseSettingsV2("/api", "tok");
    expect(settings.offlineModeEnforced).toBe(true);
  });
});
