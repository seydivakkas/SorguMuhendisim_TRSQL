import { useCallback, useEffect, useRef, useState } from "react";
import { fetchConnectionsV2, fetchHealth, fetchReadyWithStatus } from "./api/client";
import { resolvePostgresConnections } from "./utils/connectionSelection";
import {
  ConnectionsFeature,
  HistoryFeature,
  SchemaExplorerFeature,
  SchemaGraphFeature,
  SqlEditorFeature,
} from "./features/DataAndSchemaFeatures";
import {
  DashboardFeature,
  KnowledgeFeature,
  MetricsFeature,
} from "./features/GovernanceAndAnalyticsFeatures";
import {
  AuditFeature,
  BenchmarkFeature,
  CompareFeature,
  RuntimeFeature,
  SecurityFeature,
  SettingsFeature,
} from "./features/OpsAndResearchFeatures";
import { OverviewFeature } from "./features/OverviewFeature";
import {
  WorkspaceFeature,
  type StudioWorkspaceBridge,
} from "./features/WorkspaceFeature";
import { RouteGuard } from "./router/RouteGuard";
import { RouterProvider, useRouter } from "./router/Router";
import { StudioShell } from "./shell/StudioShell";
import { DEFAULT_CONNECTIONS, type HealthPillStatus } from "./shell/TopBar";
import { ScopeProvider, useScope } from "./state/ScopeProvider";
import type {
  ApprovalTokenV2,
  AuthIdentity,
  ConnectionOption,
  PipelineOutcome,
  PlanV2Preview,
} from "./types/contracts";

function StudioRouteContent() {
  const { route, navigate } = useRouter();
  const { connectionId, setConnectionId, authStatus, onScopePurge } =
    useScope();

  const [questionDraft, setQuestionDraft] = useState<string>("");
  const [activePlan, setActivePlanState] = useState<PlanV2Preview | null>(null);
  const [activeApproval, setActiveApproval] =
    useState<ApprovalTokenV2 | null>(null);
  const [activeOutcome, setActiveOutcome] = useState<PipelineOutcome | null>(
    null,
  );
  const preserveQuestionRef = useRef<boolean>(false);

  useEffect(() => {
    return onScopePurge(() => {
      setActivePlanState(null);
      setActiveApproval(null);
      setActiveOutcome(null);
      if (preserveQuestionRef.current) {
        preserveQuestionRef.current = false;
      } else {
        setQuestionDraft("");
      }
    });
  }, [onScopePurge]);

  useEffect(() => {
    if (authStatus !== "authenticated") {
      setActivePlanState(null);
      setActiveApproval(null);
      setActiveOutcome(null);
    }
  }, [authStatus]);

  const setActivePlan = useCallback(
    (plan: PlanV2Preview | null, sourceQuestion?: string) => {
      setActivePlanState(plan);
      if (sourceQuestion !== undefined) {
        setQuestionDraft(sourceQuestion);
      }
    },
    [],
  );

  const handleReloadFromHistory = useCallback(
    (question: string, targetConnectionId: string) => {
      setActivePlanState(null);
      setActiveApproval(null);
      setActiveOutcome(null);
      setQuestionDraft(question);
      if (targetConnectionId && targetConnectionId !== connectionId) {
        preserveQuestionRef.current = true;
        setConnectionId(targetConnectionId);
      }
      navigate("/workspace");
    },
    [connectionId, navigate, setConnectionId],
  );

  const handleOpenDrilldownPlan = useCallback((plan: PlanV2Preview) => {
    setActivePlanState(plan);
    setActiveApproval(null);
    setActiveOutcome(null);
  }, []);

  const bridge: StudioWorkspaceBridge = {
    questionDraft,
    setQuestionDraft,
    activePlan,
    setActivePlan,
    activeApproval,
    setActiveApproval,
    activeOutcome,
    setActiveOutcome,
  };

  switch (route.id) {
    case "overview":
      return <OverviewFeature />;
    case "workspace":
      return <WorkspaceFeature bridge={bridge} />;
    case "sql":
      return <SqlEditorFeature bridge={bridge} />;
    case "history":
      return <HistoryFeature onReloadQuestion={handleReloadFromHistory} />;
    case "connections":
      return <ConnectionsFeature />;
    case "schema_explorer":
      return <SchemaExplorerFeature />;
    case "schema_graph":
      return <SchemaGraphFeature />;
    case "knowledge":
      return <KnowledgeFeature />;
    case "metrics_catalog":
      return <MetricsFeature />;
    case "dashboard":
      return (
        <DashboardFeature onOpenDrilldownPlan={handleOpenDrilldownPlan} />
      );
    case "benchmark":
      return <BenchmarkFeature />;
    case "compare":
      return <CompareFeature />;
    case "runtime":
      return <RuntimeFeature />;
    case "security":
      return <SecurityFeature />;
    case "audit":
      return <AuditFeature />;
    case "settings":
      return <SettingsFeature />;
    case "forbidden":
    case "not_found":
      return null;
  }
}

function StudioAppContainer() {
  const { apiBaseUrl, contextEpoch, registerAbort, isCurrentScope, token, authStatus, connectionId, setConnectionId } =
    useScope();
  const [liveConnections, setLiveConnections] = useState<readonly ConnectionOption[]>([]);
  useEffect(() => {
    if (authStatus !== "authenticated") {
      setLiveConnections([]);
      return;
    }
    const epoch = contextEpoch;
    const signal = registerAbort("shell-connections");
    setLiveConnections([]);
    void fetchConnectionsV2(apiBaseUrl, token, signal).then((view) => {
      if (signal.aborted || !isCurrentScope(epoch)) return;
      const resolved = resolvePostgresConnections(view, connectionId);
      setLiveConnections(resolved.options);
      if (resolved.selectedId && resolved.selectedId !== connectionId) {
        setConnectionId(resolved.selectedId);
      }
    }).catch(() => {
      if (!signal.aborted && isCurrentScope(epoch)) setLiveConnections([]);
    });
    return () => { /* scope provider aborts stale requests */ };
  }, [apiBaseUrl, authStatus, token, contextEpoch, connectionId, registerAbort, isCurrentScope, setConnectionId]);
  const [healthStatus, setHealthStatus] =
    useState<HealthPillStatus>("checking");
  const [healthDetail, setHealthDetail] = useState<string>("");

  const checkHealth = useCallback(async () => {
    const capturedEpoch = contextEpoch;
    const signal = registerAbort("shell-health");
    setHealthStatus("checking");

    try {
      const res = await fetchHealth(apiBaseUrl, signal);
      if (signal.aborted || !isCurrentScope(capturedEpoch)) {
        return;
      }
      if (res.status !== "ok") {
        setHealthStatus("offline");
        setHealthDetail(`Beklenmeyen durum: ${res.status}`);
        return;
      }

      try {
        const readySignal = registerAbort("shell-ready");
        const { httpStatus, readiness } = await fetchReadyWithStatus(
          apiBaseUrl,
          readySignal,
        );
        if (readySignal.aborted || !isCurrentScope(capturedEpoch)) {
          return;
        }
        if (httpStatus === 200 && readiness.ready) {
          setHealthStatus("online_ready");
          setHealthDetail("Sunucu /health ve /ready yanıtları hazır.");
        } else {
          setHealthStatus("online_not_ready");
          setHealthDetail(
            `Sunucu /health ok, /ready hazır değil (${httpStatus}).`,
          );
        }
      } catch {
        if (isCurrentScope(capturedEpoch)) {
          setHealthStatus("online_health_only");
          setHealthDetail("Sunucu /health yanıtı: ok");
        }
      }
    } catch (err) {
      if (
        signal.aborted ||
        (err instanceof DOMException && err.name === "AbortError")
      ) {
        return;
      }
      if (!isCurrentScope(capturedEpoch)) {
        return;
      }
      setHealthStatus("offline");
      setHealthDetail(
        err instanceof Error ? err.message : "API sağlık kontrolü başarısız",
      );
    }
  }, [apiBaseUrl, contextEpoch, isCurrentScope, registerAbort]);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return (
    <StudioShell
      connections={authStatus === "authenticated" ? liveConnections : DEFAULT_CONNECTIONS}
      healthStatus={healthStatus}
      healthDetail={healthDetail}
      onRefreshHealth={() => void checkHealth()}
    >
      <RouteGuard>
        <StudioRouteContent />
      </RouteGuard>
    </StudioShell>
  );
}

export interface AppProps {
  readonly initialPath?: string;
  readonly isProduction?: boolean;
  readonly initialActor?: AuthIdentity | null;
  readonly initialToken?: string;
  readonly autoFetchIdentity?: boolean;
}

export function App({
  initialPath,
  isProduction,
  initialActor,
  initialToken,
  autoFetchIdentity,
}: AppProps = {}) {
  return (
    <ScopeProvider
      isProduction={isProduction}
      initialActor={initialActor}
      initialToken={initialToken}
      autoFetchIdentity={autoFetchIdentity}
    >
      <RouterProvider initialPath={initialPath}>
        <StudioAppContainer />
      </RouterProvider>
    </ScopeProvider>
  );
}

export default App;
