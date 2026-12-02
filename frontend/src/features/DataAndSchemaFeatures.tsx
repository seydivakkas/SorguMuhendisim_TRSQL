import { useState } from "react";
import {
  clearHistoryV2,
  createConnectionV2,
  explainSqlV2,
  fetchConnectionsV2,
  fetchHistoryV2,
  fetchSchemaGraphV2,
  fetchSchemaV2,
  selectConnectionV2,
  validateSqlV2,
} from "../api/client";
import { Connections } from "../pages/Connections";
import { History } from "../pages/History";
import { SchemaExplorer } from "../pages/SchemaExplorer";
import { SchemaGraph } from "../pages/SchemaGraph";
import { SqlEditor } from "../pages/SqlEditor";
import { useRouter } from "../router/Router";
import { useScope } from "../state/ScopeProvider";
import type {
  ConnectionView,
  HistoryView,
  SchemaGraphView,
  SchemaView,
  ScopedHistoryItem,
  SqlEditorState,
} from "../types/contracts";
import { formatMutationError, useScopedResource } from "./useScopedResource";
import type { StudioWorkspaceBridge } from "./WorkspaceFeature";

export function ConnectionsFeature() {
  const { apiBaseUrl, token, authStatus, setConnectionId, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { resource, data, errorMessage, refetch, setData } = useScopedResource<ConnectionView>(
    "studio-connections",
    (signal) => fetchConnectionsV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleSelect = async (nextId: string) => {
    setMutationError(null);
    try {
      const resp = await selectConnectionV2(apiBaseUrl, token, nextId);
      if (data) {
        setData({
          ...data,
          activeConnectionId: resp.activeConnectionId,
        });
      }
      setConnectionId(resp.activeConnectionId);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleCreate = async (payload: {
    connectionId: string;
    dialect: string;
    secretRef: string;
  }) => {
    setMutationError(null);
    try {
      await createConnectionV2(apiBaseUrl, token, payload);
      refetch();
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const displayError = mutationError ?? errorMessage;

  return (
    <div data-testid="feature-connections" aria-busy={resource.status === "loading"}>
      <Connections
        view={data}
        externalError={displayError}
        onSelectConnection={(id) => void handleSelect(id)}
        onSubmitCreate={(payload) => void handleCreate(payload)}
      />
    </div>
  );
}

export function SchemaExplorerFeature() {
  const { apiBaseUrl, token, authStatus, connectionId } = useScope();

  const trimmedConn = connectionId.trim();
  const activeConn = !trimmedConn || trimmedConn === "demo" ? "conn-erp-a" : trimmedConn;
  const { resource, data, errorMessage, refetch } = useScopedResource<SchemaView>(
    "studio-schema-explorer",
    (signal) => fetchSchemaV2(apiBaseUrl, token, activeConn, signal),
    [activeConn],
    {
      enabled: authStatus === "authenticated",
      isEmpty: (view) => view.entries.length === 0,
    },
  );

  return (
    <div data-testid="feature-schema-explorer" aria-busy={resource.status === "loading"}>
      {errorMessage && (
        <p role="alert" data-testid="schema-explorer-error">
          {errorMessage}
        </p>
      )}
      <SchemaExplorer
        view={data}
        loading={resource.status === "loading"}
        onRefresh={refetch}
      />
    </div>
  );
}

export function SchemaGraphFeature() {
  const { apiBaseUrl, token, authStatus, connectionId } = useScope();
  const { navigate } = useRouter();

  const trimmedConn = connectionId.trim();
  const activeConn = !trimmedConn || trimmedConn === "demo" ? "conn-erp-a" : trimmedConn;
  const { resource, data, errorMessage } = useScopedResource<SchemaGraphView>(
    "studio-schema-graph",
    (signal) => fetchSchemaGraphV2(apiBaseUrl, token, activeConn, signal),
    [activeConn],
    {
      enabled: authStatus === "authenticated",
      isEmpty: (graph) => graph.nodes.length === 0,
    },
  );

  return (
    <div data-testid="feature-schema-graph" aria-busy={resource.status === "loading"}>
      {errorMessage && (
        <p role="alert" data-testid="schema-graph-error">
          {errorMessage}
        </p>
      )}
      <SchemaGraph
        graph={data}
        onInspectTable={() => navigate("/schema/explorer")}
      />
    </div>
  );
}

interface SqlEditorFeatureProps {
  readonly bridge: StudioWorkspaceBridge;
}

export function SqlEditorFeature({ bridge }: SqlEditorFeatureProps) {
  const { apiBaseUrl, token, actor, connectionId, logout } = useScope();
  const { activePlan, activeApproval, setActivePlan, setActiveApproval } = bridge;

  const [explainText, setExplainText] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);

  const canEditSql = Boolean(actor?.capabilities.includes("sql:edit"));
  const baseSql =
    activePlan?.sqlPreview?.trim() ||
    "SELECT d.dealer_name, SUM(s.net_amount) AS net_ciro FROM erp_a.dealers d JOIN erp_a.sales s ON d.dealer_id = s.dealer_id GROUP BY d.dealer_name LIMIT 10";

  const editorState: SqlEditorState = {
    originalSql: baseSql,
    currentSql: baseSql,
    readOnly: !canEditSql,
    canEditSql,
    hasValidApprovalToken: Boolean(
      activeApproval && activePlan && activeApproval.planId === activePlan.planId,
    ),
    explainPlanText: explainText,
    isSyntheticFixture: activePlan?.isSyntheticFixture ?? true,
  };

  const handleExplain = async (sql: string) => {
    setMutationError(null);
    try {
      const res = await explainSqlV2(apiBaseUrl, token, {
        connectionId: connectionId.trim() || "conn-erp-a",
        sql,
      });
      setExplainText(res.explainPlanText);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleValidateCandidate = async (editedSql: string) => {
    setMutationError(null);
    try {
      const nextPlan = await validateSqlV2(apiBaseUrl, token, {
        connectionId: connectionId.trim() || "conn-erp-a",
        sql: editedSql,
        basePlanId: activePlan?.planId ?? null,
      });
      setActivePlan(nextPlan, bridge.questionDraft || "Düzenlenmiş SQL Adayı");
      setActiveApproval(null);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-sql-editor">
      <SqlEditor
        state={editorState}
        externalError={mutationError}
        onRequestExplainOnly={(sql) => void handleExplain(sql)}
        onSubmitForApproval={(editedSql) => void handleValidateCandidate(editedSql)}
      />
    </div>
  );
}

interface HistoryFeatureProps {
  readonly onReloadQuestion: (question: string, targetConnectionId: string) => void;
}

export function HistoryFeature({ onReloadQuestion }: HistoryFeatureProps) {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage, setData } = useScopedResource<HistoryView>(
    "studio-history",
    (signal) => fetchHistoryV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleClear = async () => {
    setMutationError(null);
    try {
      await clearHistoryV2(apiBaseUrl, token);
      if (data) {
        setData({ ...data, items: [] });
      }
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleReload = (item: ScopedHistoryItem) => {
    onReloadQuestion(item.question, item.connectionId);
  };

  const displayError = mutationError ?? errorMessage;

  return (
    <div data-testid="feature-history">
      {displayError && (
        <p role="alert" data-testid="history-error-alert">
          {displayError}
        </p>
      )}
      <History
        view={data}
        onReloadItem={handleReload}
        onClearCache={() => void handleClear()}
        onLogout={logout}
      />
    </div>
  );
}
