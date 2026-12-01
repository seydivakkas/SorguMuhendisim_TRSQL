/**
 * TypeScript mirrors of ``backend/core/contracts.py`` and ``backend/api/app.py``.
 *
 * L0 client rules (frontend/README.md):
 * - Zero client-side security decisions.
 * - Consume ``PipelineOutcome`` and ``ResultReport`` faithfully.
 * - Never recalculate or synthesize numeric results on the client (ADR-0008).
 */

export const OutcomeStatus = {
  ANSWERED: "answered",
  NEEDS_CLARIFICATION: "needs_clarification",
  REJECTED: "rejected",
  RETRY_BUDGET_EXHAUSTED: "retry_budget_exhausted",
  ERROR: "error",
} as const;

export type OutcomeStatus = (typeof OutcomeStatus)[keyof typeof OutcomeStatus];

export type ChartKind = "bar" | "line" | "pie" | "table";

export type CellValue = string | number | boolean | null;

export interface ChartSpec {
  readonly kind: ChartKind;
  readonly x?: string | null;
  readonly y?: string | null;
}

export interface ResultReport {
  readonly title: string;
  readonly summary: string;
  readonly columns: readonly string[];
  readonly rows: readonly (readonly CellValue[])[];
  readonly chart: ChartSpec;
  readonly sql: string;
  readonly metrics_used: readonly string[];
  readonly truncated: boolean;
}

export interface PipelineOutcome {
  readonly request_id: string;
  readonly status: OutcomeStatus;
  readonly attempts: number;
  readonly report: ResultReport | null;
  readonly clarification: string | null;
  readonly reason: string | null;
}

export interface JoinStep {
  readonly from_table: string;
  readonly from_column: string;
  readonly to_table: string;
  readonly to_column: string;
}

export interface PlanPreview {
  readonly request_id: string;
  readonly status: OutcomeStatus;
  readonly intent: string;
  readonly tables: readonly string[];
  readonly columns: readonly string[];
  readonly join_path: readonly JoinStep[];
  readonly metrics: readonly string[];
  readonly rules: readonly string[];
  readonly clarification: string | null;
  readonly template_matched: string | null;
}

export interface QueryBody {
  readonly question: string;
  readonly connection_id: string;
}

export interface HealthResponse {
  readonly status: string;
}

export type ComponentStatus = "ok" | "degraded" | "unavailable";

export interface ComponentHealth {
  readonly name: string;
  readonly status: ComponentStatus;
  readonly message: string;
}

export interface HealthView {
  readonly status: ComponentStatus | null;
  readonly ready: boolean | null;
  readonly components: readonly ComponentHealth[];
  readonly queueDepth: number | null;
  readonly activeModelProfile: string | null;
  readonly databaseStatus: ComponentStatus | null;
  readonly checkedAt: string | null;
  readonly isSyntheticFixture?: boolean;
}

export interface RuntimeProfileOption {
  readonly profileId: string;
  readonly displayName: string;
  readonly estimatedVramMib: number;
  readonly licenseCompliant: boolean;
}

export interface RuntimeLeaseInfo {
  readonly leaseId: string;
  readonly holderTenantId: string;
  readonly activeModelId: string;
}

export interface RuntimeView {
  readonly activeProfileId: string | null;
  readonly availableProfiles: readonly RuntimeProfileOption[];
  readonly vramBudgetMib: number;
  readonly processVramMib: number | null;
  readonly deviceVramMib: number | null;
  readonly queueDepth: number | null;
  readonly activeLease: RuntimeLeaseInfo | null;
  readonly canSwapModel: boolean;
  readonly isSyntheticFixture?: boolean;
}

export type RelationCardinality = "1:1" | "N:1" | "1:N" | "unknown";

export interface SchemaGraphColumn {
  readonly name: string;
  readonly dataType: string;
  readonly isPrimaryKey: boolean;
}

export interface SchemaGraphNode {
  readonly qualifiedName: string;
  readonly tableName: string;
  readonly schemaName?: string;
  readonly columns: readonly SchemaGraphColumn[];
}

export interface SchemaGraphEdge {
  readonly constraintName: string;
  readonly fromTable: string;
  readonly fromColumns: readonly string[];
  readonly toTable: string;
  readonly toColumns: readonly string[];
  readonly cardinality: RelationCardinality;
}

export interface SchemaGraphView {
  readonly connectionId: string;
  readonly scopeHash: string;
  readonly nodes: readonly SchemaGraphNode[];
  readonly edges: readonly SchemaGraphEdge[];
  readonly deniedTables?: readonly string[];
  readonly isSyntheticFixture?: boolean;
}

export interface ConnectionListItem {
  readonly connectionId: string;
  readonly dialect: string;
  readonly allowedSchemas: readonly string[];
  readonly revision: number;
  readonly enabled: boolean;
  readonly ready: boolean | null;
}

export interface ConnectionView {
  readonly activeConnectionId: string | null;
  readonly connections: readonly ConnectionListItem[];
  readonly canManageConnections: boolean;
  readonly isSyntheticFixture?: boolean;
}

export interface SchemaExplorerEntry {
  readonly qualifiedTable: string;
  readonly columnName: string;
  readonly dataType: string;
  readonly nullable: boolean;
  readonly isPrimaryKey: boolean;
  readonly canonicalTerms: readonly string[];
  readonly description: string;
}

export interface SchemaView {
  readonly connectionId: string;
  readonly schemaHash: string;
  readonly scopeHash: string;
  readonly snapshotRevision: string;
  readonly entries: readonly SchemaExplorerEntry[];
  readonly isSyntheticFixture?: boolean;
}

export type GovernanceStatus = "draft" | "review" | "approved" | "retired";

export interface KnowledgeDocItem {
  readonly docId: string;
  readonly title: string;
  readonly source: string;
  readonly status: GovernanceStatus;
  readonly version: number;
  readonly contentHash: string;
  readonly authorId: string;
  readonly summary: string;
  readonly containsRawPii: boolean;
}

export interface KnowledgeView {
  readonly currentUserId: string;
  readonly canApprove: boolean;
  readonly documents: readonly KnowledgeDocItem[];
  readonly isSyntheticFixture?: boolean;
}

export interface RoleScopeSummary {
  readonly roleName: string;
  readonly allowedTables: readonly string[];
  readonly deniedColumns: readonly string[];
  readonly maxRows: number;
}

export interface PairedScenarioPreview {
  readonly caseId: string;
  readonly question: string;
  readonly authorizedVerdict: "approved" | "rejected";
  readonly unauthorizedVerdict: "approved" | "rejected";
}

export interface PolicyView {
  readonly isAdmin: boolean;
  readonly serverAuthoritativeNotice: string;
  readonly roles: readonly RoleScopeSummary[];
  readonly pairedScenarios: readonly PairedScenarioPreview[];
  readonly isSyntheticFixture?: boolean;
}

export type BenchmarkSplitRole = "dev" | "calibration" | "holdout";
export type BenchmarkRunMode = "synthetic_dry_run" | "real_gpu_eval";

export interface BenchmarkDatasetOption {
  readonly datasetId: string;
  readonly splitRole: BenchmarkSplitRole;
  readonly sampleCount: number;
}

export interface BenchmarkRunRecord {
  readonly runId: string;
  readonly mode: BenchmarkRunMode;
  readonly datasetId: string;
  readonly profileId: string;
  readonly exRate: number | null;
}

export interface ExperimentView {
  readonly splitManifestReady: boolean;
  readonly finalGpuGateApproved: boolean;
  readonly availableDatasets: readonly BenchmarkDatasetOption[];
  readonly availableProfiles: readonly string[];
  readonly previousRuns: readonly BenchmarkRunRecord[];
  readonly isSyntheticFixture?: boolean;
}

export interface ComparisonRunCard {
  readonly runId: string;
  readonly label: string;
  readonly datasetName: string;
  readonly sampleSize: number;
  readonly splitScope: "pilot" | "full";
  readonly exRate: number | null;
  readonly exDenominator: number;
  readonly ciLow: number | null;
  readonly ciHigh: number | null;
  readonly p95LatencyMs: number | null;
  readonly gitSha: string;
}

export interface ComparisonView {
  readonly baseline: ComparisonRunCard;
  readonly candidate: ComparisonRunCard;
  readonly isSyntheticFixture?: boolean;
}

export interface MetricItemView {
  readonly metricId: string;
  readonly name: string;
  readonly version: number;
  readonly status: GovernanceStatus;
  readonly formulaText: string;
  readonly previousVersionFormula?: string;
  readonly grain: readonly string[];
  readonly lineageSources: readonly string[];
}

export interface MetricView {
  readonly canActivateMetric: boolean;
  readonly metrics: readonly MetricItemView[];
  readonly isSyntheticFixture?: boolean;
}

export interface ConnectionOption {
  readonly id: string;
  readonly label: string;
  readonly description: string;
}

export interface QueryHistoryEntry {
  readonly id: string;
  readonly timestamp: string;
  readonly question: string;
  readonly connectionId: string;
  readonly outcome: PipelineOutcome;
}

export type WorkspaceStage =
  | "idle"
  | "preview_ready"
  | "approved"
  | "executing"
  | "completed"
  | "rejected"
  | "stale";

export interface QueryWorkspaceState {
  readonly stage: WorkspaceStage;
  readonly question: string;
  readonly connectionId: string;
  readonly approvalTokenId: string | null;
  readonly planHash: string | null;
  readonly scopeHash: string | null;
  readonly isStale: boolean;
  readonly rejectionReason: string | null;
  readonly outcome: PipelineOutcome | null;
  readonly isSyntheticFixture?: boolean;
}

export interface SqlEditorState {
  readonly originalSql: string;
  readonly currentSql: string;
  readonly readOnly: boolean;
  readonly canEditSql: boolean;
  readonly hasValidApprovalToken: boolean;
  readonly explainPlanText: string | null;
  readonly isSyntheticFixture?: boolean;
}

export interface AuditTimelineEvent {
  readonly eventId: string;
  readonly requestId: string;
  readonly tenantId: string;
  readonly stage: string;
  readonly status: string;
  readonly timestamp: string;
  readonly sanitizedDetail: string;
  readonly containsRawPrompt?: boolean;
}

export interface AuditView {
  readonly currentTenantId: string;
  readonly canViewGlobalMetrics: boolean;
  readonly globalRequestsTotal: number | null;
  readonly globalSecurityViolationsTotal: number | null;
  readonly events: readonly AuditTimelineEvent[];
  readonly isSyntheticFixture?: boolean;
}

export interface DashboardKpiItem {
  readonly metricId: string;
  readonly name: string;
  readonly version: number;
  readonly formattedValue: string;
  readonly unit: string;
  readonly targetReference: string | null;
}

export interface DashboardWidgetCard {
  readonly widgetId: string;
  readonly title: string;
  readonly chartKind: "bar" | "line" | "pie" | "table";
  readonly labels: readonly string[];
  readonly values: readonly number[];
  readonly truncated: boolean;
  readonly grandTotalLabel: string | null;
  readonly partialTotalLabel: string | null;
  readonly drillableLevel?: string;
}

export interface DashboardView {
  readonly dashboardId: string;
  readonly title: string;
  readonly version: number;
  readonly planHash: string;
  readonly schemaHash: string;
  readonly kpis: readonly DashboardKpiItem[];
  readonly widgets: readonly DashboardWidgetCard[];
  readonly canExport: boolean;
  readonly isSyntheticFixture?: boolean;
}

export interface ScopedHistoryItem {
  readonly requestId: string;
  readonly tenantId: string;
  readonly userId: string;
  readonly question: string;
  readonly connectionId: string;
  readonly planHash: string;
  readonly executedAt: string;
  readonly expiresAt: string;
  readonly isExpired?: boolean;
}

export interface HistoryView {
  readonly currentTenantId: string;
  readonly currentUserId: string;
  readonly sessionActive: boolean;
  readonly roleRevoked: boolean;
  readonly items: readonly ScopedHistoryItem[];
  readonly isSyntheticFixture?: boolean;
}

export interface SettingsView {
  readonly releaseId: string;
  readonly version: string;
  readonly offlineModeEnforced: boolean;
  readonly wheelsVerified: boolean;
  readonly modelsVerified: boolean;
  readonly externalNetworkCalls: number;
  readonly securityGatePassed: boolean;
  readonly scenariosPassed: number;
  readonly scenariosTotal: number;
  readonly rollbackTag: string;
  readonly highContrastEnabled: boolean;
  readonly isSyntheticFixture?: boolean;
}
