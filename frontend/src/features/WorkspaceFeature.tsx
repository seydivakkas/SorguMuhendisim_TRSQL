import { useCallback, useEffect, useRef, useState } from "react";
import {
  approvePlanV2,
  createPlanV2,
  executePlanV2,
  previewPlan,
  submitQuery,
  submitSessionTurnV2,
  TrsqlApiError,
} from "../api/client";
import { ClarificationPanel } from "../components/ClarificationPanel";
import { HistorySidebar } from "../components/HistorySidebar";
import { HitlTableConfirmation } from "../components/HitlTableConfirmation";
import { QueryBox } from "../components/QueryBox";
import { ResultChart } from "../components/ResultChart";
import { ResultTable } from "../components/ResultTable";
import { SqlViewer } from "../components/SqlViewer";
import { StatusBanner } from "../components/StatusBanner";
import { QueryWorkspace } from "../pages/QueryWorkspace";
import { useScope } from "../state/ScopeProvider";
import {
  OutcomeStatus,
  type ApprovalTokenV2,
  type PipelineOutcome,
  type PlanPreview,
  type PlanV2Preview,
  type QueryHistoryEntry,
  type QueryWorkspaceState,
  type WorkspaceStage,
} from "../types/contracts";
import { formatMutationError } from "./useScopedResource";

export interface StudioWorkspaceBridge {
  readonly questionDraft: string;
  readonly setQuestionDraft: (q: string) => void;
  readonly activePlan: PlanV2Preview | null;
  readonly setActivePlan: (plan: PlanV2Preview | null, sourceQuestion?: string) => void;
  readonly activeApproval: ApprovalTokenV2 | null;
  readonly setActiveApproval: (token: ApprovalTokenV2 | null) => void;
  readonly activeOutcome: PipelineOutcome | null;
  readonly setActiveOutcome: (outcome: PipelineOutcome | null) => void;
}

interface WorkspaceFeatureProps {
  readonly bridge: StudioWorkspaceBridge;
}

function AnonymousWorkspaceView() {
  const {
    connectionId,
    setConnectionId,
    token,
    apiBaseUrl,
    contextEpoch,
    registerAbort,
    isCurrentScope,
    onScopePurge,
  } = useScope();

  const [question, setQuestion] = useState<string>("");
  const [activeQuestion, setActiveQuestion] = useState<string>("");
  const [hitlEnabled, setHitlEnabled] = useState<boolean>(true);
  const [pendingPreflightQuestion, setPendingPreflightQuestion] = useState<
    string | null
  >(null);
  const [planPreview, setPlanPreview] = useState<PlanPreview | null>(null);
  const [isPlanLoading, setIsPlanLoading] = useState<boolean>(false);
  const [planError, setPlanError] = useState<string | null>(null);

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [outcome, setOutcome] = useState<PipelineOutcome | null>(null);
  const [clientError, setClientError] = useState<string | null>(null);
  const [reportConfirmedIds, setReportConfirmedIds] = useState<
    Record<string, boolean>
  >({});

  const [history, setHistory] = useState<QueryHistoryEntry[]>([]);
  const [selectedHistoryId, setSelectedHistoryId] = useState<string | null>(
    null,
  );

  const purgeWorkspaceState = useCallback(() => {
    setPendingPreflightQuestion(null);
    setPlanPreview(null);
    setIsPlanLoading(false);
    setPlanError(null);
    setIsLoading(false);
    setOutcome(null);
    setClientError(null);
    setReportConfirmedIds({});
    setHistory([]);
    setSelectedHistoryId(null);
  }, []);

  useEffect(() => {
    return onScopePurge(purgeWorkspaceState);
  }, [onScopePurge, purgeWorkspaceState]);

  const executeQuery = useCallback(
    async (queryText: string) => {
      const cleaned = queryText.trim();
      if (!cleaned) {
        return;
      }
      const capturedEpoch = contextEpoch;
      const signal = registerAbort("workspace-query");

      setIsLoading(true);
      setClientError(null);
      setPendingPreflightQuestion(null);
      setPlanPreview(null);
      setPlanError(null);
      setActiveQuestion(cleaned);

      try {
        const result = await submitQuery(
          apiBaseUrl,
          token,
          {
            question: cleaned,
            connection_id: connectionId.trim() || "demo",
          },
          signal,
        );
        if (signal.aborted || !isCurrentScope(capturedEpoch)) {
          return;
        }
        setOutcome(result);

        const nowLabel = new Date().toLocaleTimeString("tr-TR", {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        });
        const entry: QueryHistoryEntry = {
          id: result.request_id,
          timestamp: nowLabel,
          question: cleaned,
          connectionId: connectionId.trim() || "demo",
          outcome: result,
        };
        setHistory((prev) => [entry, ...prev.slice(0, 49)]);
        setSelectedHistoryId(entry.id);
      } catch (err) {
        if (
          signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError") ||
          !isCurrentScope(capturedEpoch)
        ) {
          return;
        }
        setOutcome(null);
        setClientError(
          err instanceof TrsqlApiError
            ? err.message
            : "Sorgu gönderilirken beklenmeyen bir hata oluştu.",
        );
      } finally {
        if (isCurrentScope(capturedEpoch)) {
          setIsLoading(false);
        }
      }
    },
    [
      apiBaseUrl,
      connectionId,
      contextEpoch,
      isCurrentScope,
      registerAbort,
      token,
    ],
  );

  const loadPlanPreflight = useCallback(
    async (queryText: string) => {
      const capturedEpoch = contextEpoch;
      const signal = registerAbort("workspace-plan");

      setClientError(null);
      setPendingPreflightQuestion(queryText);
      setPlanPreview(null);
      setPlanError(null);
      setIsPlanLoading(true);
      try {
        const plan = await previewPlan(
          apiBaseUrl,
          token,
          {
            question: queryText,
            connection_id: connectionId.trim() || "demo",
          },
          signal,
        );
        if (signal.aborted || !isCurrentScope(capturedEpoch)) {
          return;
        }
        setPlanPreview(plan);
      } catch (err) {
        if (
          signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError") ||
          !isCurrentScope(capturedEpoch)
        ) {
          return;
        }
        setPlanError(
          err instanceof TrsqlApiError
            ? err.message
            : "Plan önizlemesi alınırken beklenmeyen bir hata oluştu.",
        );
      } finally {
        if (isCurrentScope(capturedEpoch)) {
          setIsPlanLoading(false);
        }
      }
    },
    [
      apiBaseUrl,
      connectionId,
      contextEpoch,
      isCurrentScope,
      registerAbort,
      token,
    ],
  );

  const handleQuerySubmit = () => {
    const cleaned = question.trim();
    if (!cleaned) {
      return;
    }
    if (hitlEnabled) {
      void loadPlanPreflight(cleaned);
    } else {
      void executeQuery(cleaned);
    }
  };

  const handleSelectHistory = (entry: QueryHistoryEntry) => {
    if (entry.connectionId !== connectionId) {
      setConnectionId(entry.connectionId);
      return;
    }
    setSelectedHistoryId(entry.id);
    setQuestion(entry.question);
    setActiveQuestion(entry.question);
    setOutcome(entry.outcome);
    setClientError(null);
    setPendingPreflightQuestion(null);
    setPlanPreview(null);
    setPlanError(null);
  };

  return (
    <div className="workspace studio-workspace-grid">
      <HistorySidebar
        items={history}
        selectedId={selectedHistoryId}
        onSelect={handleSelectHistory}
        onClear={() => {
          setHistory([]);
          setSelectedHistoryId(null);
        }}
      />

      <div className="main-column">
        <QueryBox
          question={question}
          onQuestionChange={(val) => {
            setQuestion(val);
            if (pendingPreflightQuestion !== null) {
              setPendingPreflightQuestion(null);
              setPlanPreview(null);
              setPlanError(null);
            }
          }}
          onSubmit={handleQuerySubmit}
          isLoading={isLoading}
          hitlEnabled={hitlEnabled}
          onHitlToggle={setHitlEnabled}
        />

        {pendingPreflightQuestion && (
          <HitlTableConfirmation
            mode="preflight"
            question={pendingPreflightQuestion}
            connectionId={connectionId.trim() || "demo"}
            isLoading={isLoading}
            planPreview={planPreview}
            isPlanLoading={isPlanLoading}
            planError={planError}
            onApprove={() => void executeQuery(pendingPreflightQuestion)}
            onCancel={() => {
              setPendingPreflightQuestion(null);
              setPlanPreview(null);
              setPlanError(null);
            }}
          />
        )}

        <StatusBanner
          outcome={outcome ?? undefined}
          clientError={clientError}
          onEditQuestion={() => {
            if (activeQuestion) {
              setQuestion(activeQuestion);
            }
          }}
        />

        {outcome?.status === OutcomeStatus.NEEDS_CLARIFICATION && (
          <ClarificationPanel
            originalQuestion={activeQuestion || question}
            clarification={
              outcome.clarification ||
              "Sorunuzda belirsizlik tespit edildi; lütfen kapsamı netleştirin."
            }
            requestId={outcome.request_id}
            isLoading={isLoading}
            onRefineSubmit={(refined) => {
              setQuestion(refined);
              void executeQuery(refined);
            }}
          />
        )}

        {outcome?.status === OutcomeStatus.ANSWERED && outcome.report && (
          <div className="results-grid">
            <section className="card" aria-labelledby="report-summary-title">
              <div className="card-header">
                <h2 id="report-summary-title" className="card-title">
                  {outcome.report.title}
                </h2>
                <span className="badge ok">
                  Deterministik Özet · İstek {outcome.request_id.slice(0, 8)}
                </span>
              </div>
              <div className="summary-box">{outcome.report.summary}</div>
            </section>

            <HitlTableConfirmation
              mode="report"
              sql={outcome.report.sql}
              metricsUsed={outcome.report.metrics_used}
              connectionId={connectionId.trim() || "demo"}
              confirmed={Boolean(reportConfirmedIds[outcome.request_id])}
              onToggleConfirm={() =>
                setReportConfirmedIds((prev) => ({
                  ...prev,
                  [outcome.request_id]: !prev[outcome.request_id],
                }))
              }
            />

            <ResultChart report={outcome.report} />
            <ResultTable report={outcome.report} />
            <SqlViewer
              sql={outcome.report.sql}
              attempts={outcome.attempts}
              metricsUsed={outcome.report.metrics_used}
            />
          </div>
        )}
      </div>
    </div>
  );
}

function AuthenticatedWorkspaceView({ bridge }: WorkspaceFeatureProps) {
  const {
    connectionId,
    token,
    apiBaseUrl,
    contextEpoch,
    registerAbort,
    isCurrentScope,
    logout,
  } = useScope();

  const {
    questionDraft,
    setQuestionDraft,
    activePlan,
    setActivePlan,
    activeApproval,
    setActiveApproval,
    activeOutcome,
    setActiveOutcome,
  } = bridge;

  const [hitlEnabled, setHitlEnabled] = useState<boolean>(true);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isExecuting, setIsExecuting] = useState<boolean>(false);
  const [isStale, setIsStale] = useState<boolean>(false);
  const [apiAlert, setApiAlert] = useState<string | null>(null);
  const [sessionRevision, setSessionRevision] = useState<number>(1);
  const inFlightExecRef = useRef<boolean>(false);

  const resolveActiveConnectionId = (): string => {
    const trimmed = connectionId.trim();
    return !trimmed || trimmed === "demo" ? "conn-erp-a" : trimmed;
  };

  const handleQuestionChange = (nextQuestion: string) => {
    setQuestionDraft(nextQuestion);
    setApiAlert(null);
    if (!nextQuestion.trim() && activePlan) {
      setActivePlan(null);
      setActiveApproval(null);
      setActiveOutcome(null);
      setIsStale(false);
      return;
    }
    if (activePlan) {
      setIsStale(true);
      setActiveApproval(null);
    }
  };

  const handleClearPreview = () => {
    setActivePlan(null);
    setActiveApproval(null);
    setActiveOutcome(null);
    setIsStale(false);
    setApiAlert(null);
  };

  const handleCreatePlan = async () => {
    const cleaned = questionDraft.trim();
    if (!cleaned || isLoading) {
      return;
    }
    const capturedEpoch = contextEpoch;
    const signal = registerAbort("workspace-v2-plan");
    setIsLoading(true);
    setApiAlert(null);
    setIsStale(false);
    setActiveApproval(null);
    setActiveOutcome(null);

    try {
      const plan = await createPlanV2(
        apiBaseUrl,
        token,
        { question: cleaned, connectionId: resolveActiveConnectionId() },
        signal,
      );
      if (signal.aborted || !isCurrentScope(capturedEpoch)) {
        return;
      }
      setActivePlan(plan, cleaned);
    } catch (err) {
      if (
        signal.aborted ||
        (err instanceof DOMException && err.name === "AbortError") ||
        !isCurrentScope(capturedEpoch)
      ) {
        return;
      }
      setApiAlert(formatMutationError(err, logout));
    } finally {
      if (isCurrentScope(capturedEpoch)) {
        setIsLoading(false);
      }
    }
  };

  const handleRefineClarification = async (refinedQuestion: string) => {
    const rawTrimmed = refinedQuestion.trim();
    const baseTrimmed = questionDraft.trim();
    const prefix = `${baseTrimmed} (`;
    const cleaned =
      baseTrimmed && rawTrimmed.startsWith(prefix) && rawTrimmed.endsWith(")")
        ? rawTrimmed.slice(prefix.length, -1).trim()
        : rawTrimmed;
    if (!cleaned || isLoading) {
      return;
    }
    const capturedEpoch = contextEpoch;
    const signal = registerAbort("workspace-v2-turn");
    setIsLoading(true);
    setApiAlert(null);
    setQuestionDraft(cleaned);

    try {
      const resp = await submitSessionTurnV2(
        apiBaseUrl,
        token,
        activePlan?.planId ?? "session-active",
        {
          question: cleaned,
          connectionId: resolveActiveConnectionId(),
          expectedRevision: sessionRevision,
        },
        signal,
      );
      if (signal.aborted || !isCurrentScope(capturedEpoch)) {
        return;
      }
      setSessionRevision(resp.revision + 1);
      if (resp.plan) {
        setActivePlan(resp.plan, cleaned);
        setIsStale(false);
        setActiveApproval(null);
      }
      if (resp.outcome) {
        setActiveOutcome(resp.outcome);
      }
    } catch (err) {
      if (
        signal.aborted ||
        (err instanceof DOMException && err.name === "AbortError") ||
        !isCurrentScope(capturedEpoch)
      ) {
        return;
      }
      setApiAlert(formatMutationError(err, logout));
    } finally {
      if (isCurrentScope(capturedEpoch)) {
        setIsLoading(false);
      }
    }
  };

  const handleApprovePlan = async () => {
    if (!activePlan || isStale || activePlan.status !== "preview_ready" || isLoading) {
      return;
    }
    const capturedEpoch = contextEpoch;
    const signal = registerAbort("workspace-v2-approve");
    setIsLoading(true);
    setApiAlert(null);

    try {
      const approved = await approvePlanV2(
        apiBaseUrl,
        token,
        activePlan.planId,
        {
          expectedVersion: activePlan.version,
          expectedPlanHash: activePlan.planHash,
          expectedScopeHash: activePlan.scopeHash,
          confirmedTables: activePlan.preview.tables,
        },
        signal,
      );
      if (signal.aborted || !isCurrentScope(capturedEpoch)) {
        return;
      }
      setActiveApproval(approved);
    } catch (err) {
      if (
        signal.aborted ||
        (err instanceof DOMException && err.name === "AbortError") ||
        !isCurrentScope(capturedEpoch)
      ) {
        return;
      }
      if (err instanceof TrsqlApiError && err.statusCode === 409) {
        setIsStale(true);
      }
      setApiAlert(formatMutationError(err, logout));
    } finally {
      if (isCurrentScope(capturedEpoch)) {
        setIsLoading(false);
      }
    }
  };

  const handleExecuteApproved = async (approvalTokenId: string) => {
    if (
      !activePlan ||
      !activeApproval ||
      isStale ||
      inFlightExecRef.current ||
      approvalTokenId !== activeApproval.approvalToken
    ) {
      return;
    }
    inFlightExecRef.current = true;
    const capturedEpoch = contextEpoch;
    const signal = registerAbort("workspace-v2-execute");
    setIsExecuting(true);
    setApiAlert(null);

    try {
      const outcome = await executePlanV2(
        apiBaseUrl,
        token,
        activePlan.planId,
        { approvalToken: approvalTokenId },
        signal,
      );
      if (signal.aborted || !isCurrentScope(capturedEpoch)) {
        return;
      }
      setActiveOutcome(outcome);
    } catch (err) {
      if (
        signal.aborted ||
        (err instanceof DOMException && err.name === "AbortError") ||
        !isCurrentScope(capturedEpoch)
      ) {
        return;
      }
      setApiAlert(formatMutationError(err, logout));
    } finally {
      inFlightExecRef.current = false;
      if (isCurrentScope(capturedEpoch)) {
        setIsExecuting(false);
      }
    }
  };

  let stage: WorkspaceStage = "idle";
  if (isExecuting) {
    stage = "executing";
  } else if (activeOutcome?.status === OutcomeStatus.ANSWERED) {
    stage = "completed";
  } else if (isStale) {
    stage = "stale";
  } else if (activePlan?.status === "rejected") {
    stage = "rejected";
  } else if (activeApproval) {
    stage = "approved";
  } else if (activePlan?.status === "preview_ready") {
    stage = "preview_ready";
  }

  const wsState: QueryWorkspaceState | null = activePlan
    ? {
        stage,
        question: questionDraft,
        connectionId: connectionId.trim() || "conn-erp-a",
        approvalTokenId: activeApproval?.approvalToken ?? null,
        planHash: activePlan.planHash,
        scopeHash: activePlan.scopeHash,
        isStale,
        rejectionReason:
          activePlan.status === "rejected"
            ? (activePlan.errorMessage ??
                "Güvenlik politikası gereği reddedildi (ADR-0005).")
            : null,
        outcome: activeOutcome,
        isSyntheticFixture: activePlan.isSyntheticFixture ?? true,
      }
    : null;

  return (
    <div className="workspace" data-testid="feature-workspace-v2">
      <QueryBox
        question={questionDraft}
        onQuestionChange={handleQuestionChange}
        onSubmit={() => void handleCreatePlan()}
        isLoading={isLoading || isExecuting}
        hitlEnabled={hitlEnabled}
        onHitlToggle={setHitlEnabled}
      />

      {!activePlan?.status || (activePlan.status !== "rejected" && !isStale)
        ? apiAlert && (
            <p role="alert" data-testid="workspace-api-alert">
              {apiAlert}
            </p>
          )
        : null}

      {activePlan?.status === "needs_clarification" && (
        <ClarificationPanel
          originalQuestion={questionDraft}
          clarification={
            activePlan.clarificationQuestions?.join(" ") ||
            activePlan.preview.explanation ||
            "Sorunuzda belirsizlik tespit edildi; lütfen kapsamı netleştirin."
          }
          requestId={activePlan.planId}
          isLoading={isLoading}
          onRefineSubmit={(refined) => void handleRefineClarification(refined)}
        />
      )}

      {activePlan && activePlan.status !== "needs_clarification" && (
        <section className="card" aria-label="Sunucu Plan Önizlemesi">
          <div className="card-header">
            <h3 className="card-title">Sunucu Doğrulanmış Plan Önizlemesi</h3>
            <button
              type="button"
              className="btn btn-sm"
              onClick={handleClearPreview}
              disabled={isLoading || isExecuting}
              data-testid="workspace-cancel-preview-btn"
            >
              Önizlemeyi Kapat
            </button>
          </div>
          {activePlan.preview.tables.length > 0 && !activePlan.sqlPreview && (
            <p>Tablolar: {activePlan.preview.tables.join(", ")}</p>
          )}
          {activePlan.preview.columns.length > 0 && (
            <p>Sütunlar: {activePlan.preview.columns.join(", ")}</p>
          )}
          {activePlan.preview.metrics.length > 0 && (
            <p>Metrikler: {activePlan.preview.metrics.join(", ")}</p>
          )}
          {activePlan.sqlPreview && (
            <pre className="sql-pre" aria-readonly="true">
              <code>{activePlan.sqlPreview}</code>
            </pre>
          )}
        </section>
      )}

      <QueryWorkspace
        state={wsState}
        onApprovePlan={() => void handleApprovePlan()}
        onExecuteApproved={(tok) => void handleExecuteApproved(tok)}
        onCancelStale={handleClearPreview}
      />

      {activeOutcome?.status === OutcomeStatus.ANSWERED && activeOutcome.report && (
        <div className="results-grid">
          <span className="badge ok">
            Deterministik Özet · İstek {activeOutcome.request_id.slice(0, 8)}
          </span>
          <ResultChart report={activeOutcome.report} />
          <ResultTable report={activeOutcome.report} />
          <SqlViewer
            sql={activeOutcome.report.sql}
            attempts={activeOutcome.attempts}
            metricsUsed={activeOutcome.report.metrics_used}
          />
        </div>
      )}
    </div>
  );
}

export function WorkspaceFeature({ bridge }: WorkspaceFeatureProps) {
  const { authStatus } = useScope();
  if (authStatus === "authenticated") {
    return <AuthenticatedWorkspaceView bridge={bridge} />;
  }
  return <AnonymousWorkspaceView />;
}
