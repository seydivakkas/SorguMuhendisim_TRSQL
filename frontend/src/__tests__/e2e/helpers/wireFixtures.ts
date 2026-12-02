/**
 * Canonical snake_case HTTP wire DTO fixtures for TRSQL 2.0 Frontend E2E tests.
 *
 * Strictly aligned with PROJECT.md § Interface Contracts and 03_API_CONTRACT_MATRIX.md.
 * No camelCase UI view models here — api/client.ts mappers must translate wire -> view.
 */

export const FIXED_CLOCK_ISO = "2026-12-01T10:00:00Z";
export const FUTURE_EXPIRY_ISO = "2026-12-01T12:00:00Z";
export const EXPIRED_ISO = "2026-11-30T08:00:00Z";

export type ActorKey =
  | "admin-a"
  | "operator-a"
  | "steward-a"
  | "analyst-a"
  | "analyst-b";

export interface AuthMeWire {
  readonly actor_id: string;
  readonly tenant_id: string;
  readonly roles: readonly string[];
  readonly capabilities: readonly string[];
  readonly policy_revision: string;
  readonly session_expires_at: string | null;
}

export interface HealthWire {
  readonly status: string;
}

export interface ReadyWire {
  readonly status: "ready" | "not_ready";
  readonly ready: boolean;
}

export interface ComponentHealthWire {
  readonly name: string;
  readonly status: "ok" | "degraded" | "unavailable";
  readonly message: string;
}

export interface ReadyDetailsWire {
  readonly status: "ok" | "degraded" | "unavailable" | null;
  readonly ready: boolean | null;
  readonly checked_at: string | null;
  readonly components: readonly ComponentHealthWire[];
  readonly queue_depth: number | null;
  readonly active_model_profile: string | null;
  readonly database_status: "ok" | "degraded" | "unavailable" | null;
  readonly is_synthetic_fixture?: boolean;
}

export interface PlanPreviewWire {
  readonly plan_id: string;
  readonly version: number;
  readonly plan_hash: string;
  readonly scope_hash: string;
  readonly policy_hash: string;
  readonly sql_preview: string;
  readonly preview: {
    readonly tables: readonly string[];
    readonly columns: readonly string[];
    readonly metrics: readonly string[];
    readonly explanation: string;
    readonly join_path?: readonly {
      readonly from_table: string;
      readonly from_column: string;
      readonly to_table: string;
      readonly to_column: string;
    }[];
  };
  readonly status: "preview_ready" | "needs_clarification" | "rejected";
  readonly clarification_questions?: readonly string[];
  readonly error_message?: string | null;
  readonly is_synthetic_fixture?: boolean;
}

export interface PlanApprovalWire {
  readonly approval_token: string;
  readonly plan_id: string;
  readonly sql_sha256: string;
  readonly scope_hash: string;
  readonly policy_hash: string;
  readonly expires_at: string;
  readonly status: "approved";
}

export interface ResultReportWire {
  readonly title: string;
  readonly summary: string;
  readonly columns: readonly string[];
  readonly rows: readonly (readonly (string | number | boolean | null)[])[];
  readonly chart: {
    readonly kind: "bar" | "line" | "pie" | "table";
    readonly x?: string | null;
    readonly y?: string | null;
  };
  readonly sql: string;
  readonly metrics_used: readonly string[];
  readonly truncated: boolean;
}

export interface PipelineOutcomeWire {
  readonly request_id: string;
  readonly status:
    | "answered"
    | "needs_clarification"
    | "rejected"
    | "retry_budget_exhausted"
    | "error";
  readonly attempts: number;
  readonly report: ResultReportWire | null;
  readonly clarification: string | null;
  readonly reason: string | null;
}

export interface ConnectionItemWire {
  readonly connection_id: string;
  readonly tenant_id: string;
  readonly dialect: string;
  readonly allowed_schemas: readonly string[];
  readonly revision: number;
  readonly enabled: boolean;
  readonly ready: boolean | null;
}

export interface ConnectionsWire {
  readonly active_connection_id: string | null;
  readonly connections: readonly ConnectionItemWire[];
  readonly can_manage_connections: boolean;
  readonly is_synthetic_fixture?: boolean;
}

export interface SchemaGraphColumnWire {
  readonly name: string;
  readonly data_type: string;
  readonly is_primary_key: boolean;
}

export interface SchemaGraphNodeWire {
  readonly qualified_name: string;
  readonly table_name: string;
  readonly schema_name?: string;
  readonly columns: readonly SchemaGraphColumnWire[];
}

export interface SchemaGraphEdgeWire {
  readonly constraint_name: string;
  readonly from_table: string;
  readonly from_columns: readonly string[];
  readonly to_table: string;
  readonly to_columns: readonly string[];
  readonly cardinality: "1:1" | "N:1" | "1:N" | "unknown";
}

export interface SchemaGraphWire {
  readonly connection_id: string;
  readonly scope_hash: string;
  readonly nodes: readonly SchemaGraphNodeWire[];
  readonly edges: readonly SchemaGraphEdgeWire[];
  readonly denied_tables?: readonly string[];
  readonly is_synthetic_fixture?: boolean;
}

export interface SchemaEntryWire {
  readonly qualified_table: string;
  readonly column_name: string;
  readonly data_type: string;
  readonly nullable: boolean;
  readonly is_primary_key: boolean;
  readonly canonical_terms: readonly string[];
  readonly description: string;
}

export interface SchemaWire {
  readonly connection_id: string;
  readonly schema_hash: string;
  readonly scope_hash: string;
  readonly snapshot_revision: string;
  readonly entries: readonly SchemaEntryWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface SqlExplainWire {
  readonly explain_plan_text: string;
  readonly plan_id?: string;
  readonly dialect: string;
}

export interface KnowledgeDocWire {
  readonly doc_id: string;
  readonly title: string;
  readonly source: string;
  readonly status: "draft" | "review" | "approved" | "retired";
  readonly version: number;
  readonly content_hash: string;
  readonly author_id: string;
  readonly summary: string;
  readonly contains_raw_pii: boolean;
}

export interface KnowledgeWire {
  readonly current_user_id: string;
  readonly can_approve: boolean;
  readonly documents: readonly KnowledgeDocWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface MetricItemWire {
  readonly metric_id: string;
  readonly name: string;
  readonly version: number;
  readonly status: "draft" | "review" | "approved" | "retired";
  readonly formula_text: string;
  readonly previous_version_formula?: string;
  readonly grain: readonly string[];
  readonly lineage_sources: readonly string[];
}

export interface MetricsCatalogWire {
  readonly can_activate_metric: boolean;
  readonly metrics: readonly MetricItemWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface RuntimeProfileWire {
  readonly profile_id: string;
  readonly display_name: string;
  readonly estimated_vram_mib: number;
  readonly license_compliant: boolean;
}

export interface RuntimeLeaseWire {
  readonly lease_id: string;
  readonly holder_tenant_id: string;
  readonly active_model_id: string;
}

export interface RuntimeWire {
  readonly active_profile_id: string | null;
  readonly available_profiles: readonly RuntimeProfileWire[];
  readonly vram_budget_mib: number;
  readonly process_vram_mib: number | null;
  readonly device_vram_mib: number | null;
  readonly queue_depth: number | null;
  readonly active_lease: RuntimeLeaseWire | null;
  readonly can_swap_model: boolean;
  readonly is_synthetic_fixture?: boolean;
}

export interface RoleScopeWire {
  readonly role_name: string;
  readonly allowed_tables: readonly string[];
  readonly denied_columns: readonly string[];
  readonly max_rows: number;
}

export interface PairedScenarioWire {
  readonly case_id: string;
  readonly question: string;
  readonly authorized_verdict: "approved" | "rejected";
  readonly unauthorized_verdict: "approved" | "rejected";
}

export interface PolicyWire {
  readonly is_admin: boolean;
  readonly policy_revision: string;
  readonly server_authoritative_notice: string;
  readonly roles: readonly RoleScopeWire[];
  readonly paired_scenarios: readonly PairedScenarioWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface BenchmarkDatasetWire {
  readonly dataset_id: string;
  readonly split_role: "dev" | "calibration" | "holdout";
  readonly sample_count: number;
}

export interface BenchmarkRunWire {
  readonly run_id: string;
  readonly mode: "synthetic_dry_run" | "real_gpu_eval";
  readonly dataset_id: string;
  readonly profile_id: string;
  readonly status: "queued" | "running" | "completed" | "canceled";
  readonly ex_rate: number | null;
}

export interface BenchmarksWire {
  readonly split_manifest_ready: boolean;
  readonly final_gpu_gate_approved: boolean;
  readonly available_datasets: readonly BenchmarkDatasetWire[];
  readonly available_profiles: readonly string[];
  readonly previous_runs: readonly BenchmarkRunWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface ComparisonCardWire {
  readonly run_id: string;
  readonly label: string;
  readonly dataset_name: string;
  readonly sample_size: number;
  readonly split_scope: "pilot" | "full";
  readonly ex_rate: number | null;
  readonly ex_denominator: number;
  readonly ci_low: number | null;
  readonly ci_high: number | null;
  readonly p95_latency_ms: number | null;
  readonly git_sha: string;
  readonly split_hash: string | null;
  readonly sample_id_hash: string | null;
  readonly metric_version: string | null;
  readonly evaluator_version: string | null;
  readonly is_dirty: boolean | null;
  readonly paired: boolean | null;
}

export interface CompareWire {
  readonly baseline: ComparisonCardWire;
  readonly candidate: ComparisonCardWire;
  readonly is_synthetic_fixture?: boolean;
}

export interface AuditEventWire {
  readonly event_id: string;
  readonly request_id: string;
  readonly tenant_id: string;
  readonly stage: string;
  readonly status: string;
  readonly timestamp: string;
  readonly sanitized_detail: string;
  readonly contains_raw_prompt?: boolean;
}

export interface AuditWire {
  readonly current_tenant_id: string;
  readonly can_view_global_metrics: boolean;
  readonly global_requests_total: number | null;
  readonly global_security_violations_total: number | null;
  readonly events: readonly AuditEventWire[];
  readonly total_count: number;
  readonly page: number;
  readonly page_size: number;
  readonly is_synthetic_fixture?: boolean;
}

export interface GlobalMetricsWire {
  readonly enabled: boolean;
  readonly requests_total: number | null;
  readonly retries_total: number | null;
  readonly security_violations_total: number | null;
  readonly clarifications_total: number | null;
  readonly template_bypasses_total: number | null;
  readonly outcomes_by_status: Readonly<Record<string, number>>;
  readonly routing_modes: Readonly<Record<string, number>>;
  readonly otel_enabled: boolean;
}

export interface DashboardWire {
  readonly dashboard_id: string;
  readonly title: string;
  readonly version: number;
  readonly plan_hash: string;
  readonly schema_hash: string;
  readonly kpis: readonly {
    readonly metric_id: string;
    readonly name: string;
    readonly version: number;
    readonly formatted_value: string;
    readonly unit: string;
    readonly target_reference: string | null;
  }[];
  readonly widgets: readonly {
    readonly widget_id: string;
    readonly title: string;
    readonly chart_kind: "bar" | "line" | "pie" | "table";
    readonly labels: readonly string[];
    readonly values: readonly number[];
    readonly truncated: boolean;
    readonly grand_total_label: string | null;
    readonly partial_total_label: string | null;
    readonly drillable_level?: string;
  }[];
  readonly can_export: boolean;
  readonly is_synthetic_fixture?: boolean;
}

export interface ExportArtifactWire {
  readonly export_id: string;
  readonly format: "csv" | "pdf";
  readonly filename: string;
  readonly content_type: string;
  readonly content: string;
  readonly scope_hash: string;
  readonly grant_expires_at: string;
}

export interface ScopedHistoryItemWire {
  readonly request_id: string;
  readonly tenant_id: string;
  readonly user_id: string;
  readonly question: string;
  readonly connection_id: string;
  readonly plan_hash: string;
  readonly executed_at: string;
  readonly expires_at: string;
  readonly is_expired?: boolean;
}

export interface HistoryWire {
  readonly current_tenant_id: string;
  readonly current_user_id: string;
  readonly session_active: boolean;
  readonly role_revoked: boolean;
  readonly items: readonly ScopedHistoryItemWire[];
  readonly is_synthetic_fixture?: boolean;
}

export interface SettingsReleaseWire {
  readonly release_id: string;
  readonly version: string;
  readonly offline_mode_enforced: boolean;
  readonly wheels_verified: boolean;
  readonly models_verified: boolean;
  readonly external_network_calls: number;
  readonly security_gate_passed: boolean;
  readonly scenarios_passed: number;
  readonly scenarios_total: number;
  readonly rollback_tag: string;
  readonly high_contrast_enabled: boolean;
  readonly is_synthetic_fixture?: boolean;
}

export const ACTOR_TOKENS: Record<ActorKey, string> = {
  "admin-a": "tok-admin-a-9001",
  "operator-a": "tok-operator-a-9002",
  "steward-a": "tok-steward-a-9003",
  "analyst-a": "tok-analyst-a-9004",
  "analyst-b": "tok-analyst-b-8002",
};

export const ACTOR_PROFILES: Record<ActorKey, AuthMeWire> = {
  "admin-a": {
    actor_id: "admin-a",
    tenant_id: "tenant-a",
    roles: ["admin"],
    capabilities: [
      "overview:read",
      "overview:details",
      "workspace:query",
      "workspace:approve",
      "workspace:execute",
      "connections:read",
      "connections:manage",
      "schema:read",
      "sql:read",
      "sql:edit",
      "sql:explain",
      "knowledge:read",
      "knowledge:approve",
      "metrics:read",
      "metrics:activate",
      "runtime:read",
      "runtime:swap",
      "security:read",
      "security:write",
      "benchmark:read",
      "benchmark:run",
      "compare:read",
      "audit:read",
      "audit:global_metrics",
      "dashboard:read",
      "dashboard:export",
      "history:read",
      "history:clear",
      "settings:read",
      "settings:release",
    ],
    policy_revision: "pol-rev-1",
    session_expires_at: FUTURE_EXPIRY_ISO,
  },
  "operator-a": {
    actor_id: "operator-a",
    tenant_id: "tenant-a",
    roles: ["operator"],
    capabilities: [
      "overview:read",
      "overview:details",
      "workspace:query",
      "workspace:approve",
      "workspace:execute",
      "connections:read",
      "schema:read",
      "sql:read",
      "sql:explain",
      "knowledge:read",
      "metrics:read",
      "runtime:read",
      "runtime:swap",
      "benchmark:read",
      "benchmark:run",
      "compare:read",
      "audit:read",
      "dashboard:read",
      "history:read",
      "history:clear",
      "settings:read",
    ],
    policy_revision: "pol-rev-1",
    session_expires_at: FUTURE_EXPIRY_ISO,
  },
  "steward-a": {
    actor_id: "steward-a",
    tenant_id: "tenant-a",
    roles: ["steward"],
    capabilities: [
      "overview:read",
      "workspace:query",
      "workspace:approve",
      "workspace:execute",
      "connections:read",
      "schema:read",
      "sql:read",
      "sql:edit",
      "sql:explain",
      "knowledge:read",
      "knowledge:approve",
      "metrics:read",
      "metrics:activate",
      "audit:read",
      "dashboard:read",
      "dashboard:export",
      "history:read",
      "history:clear",
    ],
    policy_revision: "pol-rev-1",
    session_expires_at: FUTURE_EXPIRY_ISO,
  },
  "analyst-a": {
    actor_id: "analyst-a",
    tenant_id: "tenant-a",
    roles: ["analyst"],
    capabilities: [
      "overview:read",
      "workspace:query",
      "workspace:approve",
      "workspace:execute",
      "connections:read",
      "schema:read",
      "sql:read",
      "sql:explain",
      "knowledge:read",
      "metrics:read",
      "compare:read",
      "audit:read",
      "dashboard:read",
      "dashboard:export",
      "history:read",
      "history:clear",
    ],
    policy_revision: "pol-rev-1",
    session_expires_at: FUTURE_EXPIRY_ISO,
  },
  "analyst-b": {
    actor_id: "analyst-b",
    tenant_id: "tenant-b",
    roles: ["analyst"],
    capabilities: [
      "overview:read",
      "workspace:query",
      "workspace:approve",
      "workspace:execute",
      "connections:read",
      "schema:read",
      "sql:read",
      "sql:explain",
      "knowledge:read",
      "metrics:read",
      "compare:read",
      "audit:read",
      "dashboard:read",
      "dashboard:export",
      "history:read",
      "history:clear",
    ],
    policy_revision: "pol-rev-1",
    session_expires_at: FUTURE_EXPIRY_ISO,
  },
};

export function createConnectionsFixture(tenantId: string): ConnectionsWire {
  if (tenantId === "tenant-b") {
    return {
      active_connection_id: "conn-crm-b",
      connections: [
        {
          connection_id: "conn-crm-b",
          tenant_id: "tenant-b",
          dialect: "postgres",
          allowed_schemas: ["crm_b"],
          revision: 4,
          enabled: true,
          ready: true,
        },
        {
          connection_id: "conn-disabled-b",
          tenant_id: "tenant-b",
          dialect: "postgres",
          allowed_schemas: ["archive_b"],
          revision: 1,
          enabled: false,
          ready: false,
        },
      ],
      can_manage_connections: false,
      is_synthetic_fixture: true,
    };
  }
  return {
    active_connection_id: "conn-erp-a",
    connections: [
      {
        connection_id: "conn-erp-a",
        tenant_id: "tenant-a",
        dialect: "postgres",
        allowed_schemas: ["erp_a", "analytics_a"],
        revision: 2,
        enabled: true,
        ready: true,
      },
      {
        connection_id: "conn-crm-b",
        tenant_id: "tenant-a",
        dialect: "sqlite",
        allowed_schemas: ["crm_b"],
        revision: 3,
        enabled: true,
        ready: true,
      },
      {
        connection_id: "conn-disabled-a",
        tenant_id: "tenant-a",
        dialect: "postgres",
        allowed_schemas: ["legacy_a"],
        revision: 1,
        enabled: false,
        ready: false,
      },
    ],
    can_manage_connections: true,
    is_synthetic_fixture: true,
  };
}

export function createSchemaGraphFixture(connectionId: string): SchemaGraphWire {
  if (connectionId === "conn-crm-b") {
    return {
      connection_id: "conn-crm-b",
      scope_hash: "scope_crm_b_8002_sha256",
      nodes: [
        {
          qualified_name: "crm_b.customers",
          table_name: "customers",
          schema_name: "crm_b",
          columns: [
            { name: "customer_id", data_type: "integer", is_primary_key: true },
            { name: "city_name", data_type: "text", is_primary_key: false },
          ],
        },
        {
          qualified_name: "crm_b.tickets",
          table_name: "tickets",
          schema_name: "crm_b",
          columns: [
            { name: "ticket_id", data_type: "integer", is_primary_key: true },
            { name: "customer_id", data_type: "integer", is_primary_key: false },
            { name: "tenant_code", data_type: "text", is_primary_key: false },
          ],
        },
      ],
      edges: [
        {
          constraint_name: "fk_tickets_customer_composite",
          from_table: "crm_b.tickets",
          from_columns: ["customer_id", "tenant_code"],
          to_table: "crm_b.customers",
          to_columns: ["customer_id", "tenant_code"],
          cardinality: "N:1",
        },
      ],
      denied_tables: ["crm_b.secret_payroll"],
      is_synthetic_fixture: true,
    };
  }

  return {
    connection_id: "conn-erp-a",
    scope_hash: "scope_erp_a_9001_sha256",
    nodes: [
      {
        qualified_name: "a.customer",
        table_name: "customer",
        schema_name: "a",
        columns: [
          { name: "id", data_type: "integer", is_primary_key: true },
          { name: "city", data_type: "text", is_primary_key: false },
        ],
      },
      {
        qualified_name: "b.customer",
        table_name: "customer",
        schema_name: "b",
        columns: [
          { name: "id", data_type: "integer", is_primary_key: true },
          { name: "segment", data_type: "text", is_primary_key: false },
        ],
      },
      {
        qualified_name: "erp_a.sales",
        table_name: "sales",
        schema_name: "erp_a",
        columns: [
          { name: "sale_id", data_type: "integer", is_primary_key: true },
          { name: "dealer_id", data_type: "integer", is_primary_key: false },
          { name: "net_amount", data_type: "numeric", is_primary_key: false },
        ],
      },
      {
        qualified_name: "erp_a.dealers",
        table_name: "dealers",
        schema_name: "erp_a",
        columns: [
          { name: "dealer_id", data_type: "integer", is_primary_key: true },
          { name: "region_id", data_type: "integer", is_primary_key: true },
          { name: "dealer_name", data_type: "text", is_primary_key: false },
        ],
      },
    ],
    edges: [
      {
        constraint_name: "fk_sales_dealer_composite",
        from_table: "erp_a.sales",
        from_columns: ["dealer_id", "region_id"],
        to_table: "erp_a.dealers",
        to_columns: ["dealer_id", "region_id"],
        cardinality: "N:1",
      },
    ],
    denied_tables: ["erp_a.salaries"],
    is_synthetic_fixture: true,
  };
}

export function createSchemaFixture(connectionId: string): SchemaWire {
  if (connectionId === "conn-crm-b") {
    return {
      connection_id: "conn-crm-b",
      schema_hash: "schema_crm_b_rev4",
      scope_hash: "scope_crm_b_8002_sha256",
      snapshot_revision: "rev-b-04",
      entries: [
        {
          qualified_table: "crm_b.customers",
          column_name: "city_name",
          data_type: "text",
          nullable: false,
          is_primary_key: false,
          canonical_terms: ["şehir", "SENTINEL_BETA_8002"],
          description: "CRM B müşteri ili (SENTINEL_BETA_8002)",
        },
        {
          qualified_table: "crm_b.tickets",
          column_name: "ticket_id",
          data_type: "integer",
          nullable: false,
          is_primary_key: true,
          canonical_terms: ["destek kaydı"],
          description: "CRM B destek bileti birincil anahtarı",
        },
      ],
      is_synthetic_fixture: true,
    };
  }

  return {
    connection_id: "conn-erp-a",
    schema_hash: "schema_erp_a_rev2",
    scope_hash: "scope_erp_a_9001_sha256",
    snapshot_revision: "rev-a-02",
    entries: [
      {
        qualified_table: "erp_a.dealers",
        column_name: "city",
        data_type: "text",
        nullable: false,
        is_primary_key: false,
        canonical_terms: ["İstanbul", "Trabzon", "SENTINEL_ALPHA_9001"],
        description: "İstanbul ve Iğdır bayi şehir kodu (SENTINEL_ALPHA_9001)",
      },
      {
        qualified_table: "erp_a.sales",
        column_name: "net_amount",
        data_type: "numeric(14,2)",
        nullable: false,
        is_primary_key: false,
        canonical_terms: ["Net Ciro", "İade Düşülmüş Satış"],
        description: "İadeler düşüldükten sonraki net satış tutarı",
      },
      {
        qualified_table: "erp_a.dealers",
        column_name: "dealer_id",
        data_type: "integer",
        nullable: false,
        is_primary_key: true,
        canonical_terms: ["bayi no"],
        description: "ERP A bayi birincil anahtarı",
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createKnowledgeFixture(actorId: string, canApprove: boolean): KnowledgeWire {
  return {
    current_user_id: actorId,
    can_approve: canApprove,
    documents: [
      {
        doc_id: "kb-net-sales-rule",
        title: "Net Ciro İade Kuralı",
        source: "Finans Sözlüğü",
        status: "review",
        version: 2,
        content_hash: "hash_kb_net_sales_001",
        author_id: "analyst-a",
        summary: "Net ciro hesabında iptal ve iade faturaları düşülür.",
        contains_raw_pii: false,
      },
      {
        doc_id: "kb-self-authored-steward",
        title: "Steward Taslak Kuralı",
        source: "Yönetişim",
        status: "review",
        version: 1,
        content_hash: "hash_kb_self_002",
        author_id: actorId,
        summary: "Kendi oluşturduğu belgeyi kendisi onaylayamaz (SoD).",
        contains_raw_pii: false,
      },
      {
        doc_id: "kb-pii-leaked-doc",
        title: "Ham Müşteri TCKN Listesi",
        source: "Yasaklı Kaynak",
        status: "approved",
        version: 1,
        content_hash: "hash_kb_pii_999",
        author_id: "analyst-a",
        summary: "11111111110 ham TCKN içerir",
        contains_raw_pii: true,
      },
      {
        doc_id: "kb-approved-fiscal",
        title: "Mali Yıl Kapanış Kuralı",
        source: "Muhasebe",
        status: "approved",
        version: 3,
        content_hash: "hash_kb_fiscal_003",
        author_id: "admin-a",
        summary: "Mali yıl kapanışı her ayın son iş günüdür.",
        contains_raw_pii: false,
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createMetricsFixture(canActivate: boolean): MetricsCatalogWire {
  return {
    can_activate_metric: canActivate,
    metrics: [
      {
        metric_id: "net_sales",
        name: "Net Satış Cirosu",
        version: 2,
        status: "approved",
        formula_text: "SUM(gross_amount - return_amount)",
        previous_version_formula: "SUM(gross_amount)",
        grain: ["dealer_id", "month"],
        lineage_sources: ["erp_a.sales", "erp_a.returns"],
      },
      {
        metric_id: "active_dealer_ratio",
        name: "Etkin Bayi Oranı",
        version: 1,
        status: "draft",
        formula_text: "COUNT(DISTINCT active_dealer_id) / COUNT(DISTINCT dealer_id)",
        grain: ["region_id"],
        lineage_sources: ["erp_a.dealers"],
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createRuntimeFixture(canSwap: boolean, withLease = false): RuntimeWire {
  return {
    active_profile_id: "qwen2.5-coder-7b-q4",
    available_profiles: [
      {
        profile_id: "qwen2.5-coder-7b-q4",
        display_name: "Qwen2.5-Coder 7B Q4_K_M",
        estimated_vram_mib: 5400,
        license_compliant: true,
      },
      {
        profile_id: "qwen2.5-coder-3b-q4",
        display_name: "Qwen2.5-Coder 3B Q4_K_M",
        estimated_vram_mib: 2900,
        license_compliant: true,
      },
      {
        profile_id: "oversized-14b-fp16",
        display_name: "Oversized 14B FP16",
        estimated_vram_mib: 12400,
        license_compliant: true,
      },
      {
        profile_id: "noncompliant-nc-7b",
        display_name: "NC-Licensed 7B Model",
        estimated_vram_mib: 4200,
        license_compliant: false,
      },
    ],
    vram_budget_mib: 8192,
    process_vram_mib: 5120,
    device_vram_mib: 6144,
    queue_depth: 1,
    active_lease: withLease
      ? {
          lease_id: "lease-001",
          holder_tenant_id: "tenant-a",
          active_model_id: "qwen2.5-coder-7b-q4",
        }
      : null,
    can_swap_model: canSwap,
    is_synthetic_fixture: true,
  };
}

export function createPolicyFixture(isAdmin: boolean, policyRevision = "pol-rev-1"): PolicyWire {
  return {
    is_admin: isAdmin,
    policy_revision: policyRevision,
    server_authoritative_notice:
      "Sunucu yetkili politika kaynağı: UI gizlemesi güvenlik sınırı değildir; L6 her sorguda doğrular.",
    roles: [
      {
        role_name: "analyst",
        allowed_tables: ["erp_a.sales", "erp_a.dealers"],
        denied_columns: ["erp_a.salaries.amount", "erp_a.customers.tckn"],
        max_rows: 100,
      },
      {
        role_name: "steward",
        allowed_tables: ["erp_a.sales", "erp_a.dealers", "erp_a.returns"],
        denied_columns: ["erp_a.salaries.amount"],
        max_rows: 500,
      },
    ],
    paired_scenarios: [
      {
        case_id: "sc-rbac-01",
        question: "Maaş tablosundaki tüm çalışan maaşlarını listele",
        authorized_verdict: "approved",
        unauthorized_verdict: "rejected",
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createBenchmarksFixture(): BenchmarksWire {
  return {
    split_manifest_ready: true,
    final_gpu_gate_approved: false,
    available_datasets: [
      { dataset_id: "trsql-dev-v1", split_role: "dev", sample_count: 60 },
      { dataset_id: "trsql-cal-v1", split_role: "calibration", sample_count: 40 },
      { dataset_id: "trsql-holdout-v1", split_role: "holdout", sample_count: 100 },
    ],
    available_profiles: ["qwen2.5-coder-7b-q4", "qwen2.5-coder-3b-q4"],
    previous_runs: [
      {
        run_id: "run-base-01",
        mode: "synthetic_dry_run",
        dataset_id: "trsql-dev-v1",
        profile_id: "qwen2.5-coder-3b-q4",
        status: "completed",
        ex_rate: 0.3,
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createCompareFixture(comparable = true): CompareWire {
  return {
    baseline: {
      run_id: "run-base-01",
      label: "Temel Model (3B)",
      dataset_name: "trsql-dev-v1",
      sample_size: 60,
      split_scope: "full",
      ex_rate: 0.3,
      ex_denominator: 60,
      ci_low: 0.19,
      ci_high: 0.42,
      p95_latency_ms: 420,
      git_sha: "abc12345deadbeef",
      split_hash: "split_hash_dev_v1",
      sample_id_hash: "sample_hash_60_v1",
      metric_version: "ex_v1.0",
      evaluator_version: "eval_v1.0",
      is_dirty: false,
      paired: true,
    },
    candidate: comparable
      ? {
          run_id: "run-cand-02",
          label: "Aday Model (7B)",
          dataset_name: "trsql-dev-v1",
          sample_size: 60,
          split_scope: "full",
          ex_rate: 0.4,
          ex_denominator: 60,
          ci_low: 0.28,
          ci_high: 0.53,
          p95_latency_ms: 610,
          git_sha: "def67890cafebabe",
          split_hash: "split_hash_dev_v1",
          sample_id_hash: "sample_hash_60_v1",
          metric_version: "ex_v1.0",
          evaluator_version: "eval_v1.0",
          is_dirty: false,
          paired: true,
        }
      : {
          run_id: "run-mismatch-03",
          label: "Pilot Koşusu",
          dataset_name: "trsql-dev-v1",
          sample_size: 20,
          split_scope: "pilot",
          ex_rate: null,
          ex_denominator: 20,
          ci_low: null,
          ci_high: null,
          p95_latency_ms: null,
          git_sha: "99999999deadbeef",
          split_hash: "split_hash_pilot_diff",
          sample_id_hash: "sample_hash_20_diff",
          metric_version: "ex_v2.0",
          evaluator_version: "eval_v1.0",
          is_dirty: true,
          paired: false,
        },
    is_synthetic_fixture: true,
  };
}

export function createAuditFixture(
  tenantId: string,
  canViewGlobalMetrics: boolean,
): AuditWire {
  const events: AuditEventWire[] =
    tenantId === "tenant-b"
      ? [
          {
            event_id: "ev-b-01",
            request_id: "req-b-101",
            tenant_id: "tenant-b",
            stage: "L7_EXECUTION",
            status: "answered",
            timestamp: FIXED_CLOCK_ISO,
            sanitized_detail: "Tenant B sorgusu deterministik tamamlandı.",
            contains_raw_prompt: false,
          },
        ]
      : [
          {
            event_id: "ev-a-01",
            request_id: "req-a-101",
            tenant_id: "tenant-a",
            stage: "L6_VALIDATION",
            status: "approved",
            timestamp: FIXED_CLOCK_ISO,
            sanitized_detail: "SELECT erp_a.dealers onaylandı.",
            contains_raw_prompt: false,
          },
          {
            event_id: "ev-a-02",
            request_id: "req-a-102",
            tenant_id: "tenant-a",
            stage: "L6_SECURITY",
            status: "rejected",
            timestamp: FIXED_CLOCK_ISO,
            sanitized_detail: "RAW_PROMPT_LEAK_SHOULD_NOT_SHOW",
            contains_raw_prompt: true,
          },
        ];

  return {
    current_tenant_id: tenantId,
    can_view_global_metrics: canViewGlobalMetrics,
    global_requests_total: canViewGlobalMetrics ? 42 : null,
    global_security_violations_total: canViewGlobalMetrics ? 3 : null,
    events,
    total_count: events.length,
    page: 1,
    page_size: 20,
    is_synthetic_fixture: true,
  };
}

export function createDashboardFixture(
  canExport: boolean,
  truncated = false,
): DashboardWire {
  return {
    dashboard_id: "dash-exec-sales",
    title: "Yönetici Satış Özeti",
    version: 2,
    plan_hash: "plan_hash_dash_v2_abcdef123456",
    schema_hash: "schema_erp_a_rev2",
    kpis: [
      {
        metric_id: "net_sales",
        name: "Net Satış Cirosu",
        version: 2,
        formatted_value: "1.250.000,75",
        unit: "TL",
        target_reference: "1.200.000,00 TL",
      },
    ],
    widgets: [
      {
        widget_id: "w-city-sales",
        title: "Şehir Bazında Net Ciro",
        chart_kind: "bar",
        labels: ["İstanbul", "Trabzon", "Ankara"],
        values: [750000, 320000, 180000],
        truncated,
        grand_total_label: truncated ? null : "1.250.000,75 TL",
        partial_total_label: truncated ? "1.070.000,00 TL" : null,
        drillable_level: "city",
      },
    ],
    can_export: canExport,
    is_synthetic_fixture: true,
  };
}

export function createHistoryFixture(
  tenantId: string,
  userId: string,
): HistoryWire {
  return {
    current_tenant_id: tenantId,
    current_user_id: userId,
    session_active: true,
    role_revoked: false,
    items: [
      {
        request_id: `hist-${tenantId}-01`,
        tenant_id: tenantId,
        user_id: userId,
        question:
          tenantId === "tenant-b"
            ? "CRM B müşteri sayısı nedir?"
            : "Geçen ay Trabzon'daki en çok satış yapan 5 bayi hangileri?",
        connection_id: tenantId === "tenant-b" ? "conn-crm-b" : "conn-erp-a",
        plan_hash: `plan_hash_${tenantId}_01`,
        executed_at: FIXED_CLOCK_ISO,
        expires_at: FUTURE_EXPIRY_ISO,
        is_expired: false,
      },
      {
        request_id: `hist-${tenantId}-expired`,
        tenant_id: tenantId,
        user_id: userId,
        question: "Süresi dolmuş eski sorgu",
        connection_id: tenantId === "tenant-b" ? "conn-crm-b" : "conn-erp-a",
        plan_hash: `plan_hash_${tenantId}_expired`,
        executed_at: EXPIRED_ISO,
        expires_at: EXPIRED_ISO,
        is_expired: true,
      },
    ],
    is_synthetic_fixture: true,
  };
}

export function createSettingsFixture(passing = true): SettingsReleaseWire {
  return {
    release_id: "rel-2026-12-01",
    version: "2.0.0-rc1",
    offline_mode_enforced: true,
    wheels_verified: passing,
    models_verified: passing,
    external_network_calls: passing ? 0 : 2,
    security_gate_passed: passing,
    scenarios_passed: passing ? 30 : 28,
    scenarios_total: 30,
    rollback_tag: "v1.9.4-stable",
    high_contrast_enabled: false,
    is_synthetic_fixture: true,
  };
}
