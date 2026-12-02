import { useState } from "react";
import {
  activateMetricV2,
  createExportV2,
  drilldownDashboardV2,
  fetchDashboardV2,
  fetchKnowledgeV2,
  fetchMetricsCatalogV2,
  transitionKnowledgeV2,
} from "../api/client";
import { Dashboard } from "../pages/Dashboard";
import { Knowledge } from "../pages/Knowledge";
import { Metrics } from "../pages/Metrics";
import { useRouter } from "../router/Router";
import { useScope } from "../state/ScopeProvider";
import type {
  DashboardView,
  KnowledgeView,
  MetricView,
  PlanV2Preview,
} from "../types/contracts";
import {
  formatMutationError,
  triggerBlobDownload,
  useScopedResource,
} from "./useScopedResource";

export function KnowledgeFeature() {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage, setData } = useScopedResource<KnowledgeView>(
    "studio-knowledge",
    (signal) => fetchKnowledgeV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleApproveDoc = async (docId: string) => {
    setMutationError(null);
    const current = data;
    const targetDoc = current?.documents.find((d) => d.docId === docId);
    try {
      const updatedDoc = await transitionKnowledgeV2(apiBaseUrl, token, docId, {
        action: "approve",
        expectedVersion: targetDoc?.version ?? 1,
      });
      if (current) {
        setData({
          ...current,
          documents: current.documents.map((d) =>
            d.docId === docId ? updatedDoc : d,
          ),
        });
      }
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-knowledge">
      <Knowledge
        view={data}
        externalError={mutationError ?? errorMessage}
        onApproveDoc={(docId) => void handleApproveDoc(docId)}
      />
    </div>
  );
}

export function MetricsFeature() {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [mutationStatus, setMutationStatus] = useState<string | null>(null);

  const { data, errorMessage, setData } = useScopedResource<MetricView>(
    "studio-metrics-catalog",
    (signal) => fetchMetricsCatalogV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleActivate = async (metricId: string, version: number) => {
    setMutationError(null);
    setMutationStatus(null);
    try {
      const updatedItem = await activateMetricV2(apiBaseUrl, token, metricId, {
        expectedVersion: version,
      });
      if (data) {
        setData({
          ...data,
          metrics: data.metrics.map((m) =>
            m.metricId === metricId ? updatedItem : m,
          ),
        });
      }
      setMutationStatus(
        `Metrik etkinleştirildi: ${updatedItem.metricId}@v${updatedItem.version}`,
      );
    } catch (err) {
      setMutationStatus(null);
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-metrics">
      <Metrics
        view={data}
        externalError={mutationError ?? errorMessage}
        externalStatus={mutationStatus}
        onActivateMetric={(metricId, version) =>
          void handleActivate(metricId, version)
        }
      />
    </div>
  );
}

interface DashboardFeatureProps {
  readonly onOpenDrilldownPlan: (plan: PlanV2Preview) => void;
}

export function DashboardFeature({
  onOpenDrilldownPlan,
}: DashboardFeatureProps) {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const { navigate } = useRouter();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage } = useScopedResource<DashboardView>(
    "studio-dashboard",
    (signal) => fetchDashboardV2(apiBaseUrl, token, undefined, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleExport = async (dashboardId: string, format: "csv" | "pdf") => {
    setMutationError(null);
    try {
      const artifact = await createExportV2(apiBaseUrl, token, {
        reportRef: dashboardId,
        format,
        expectedPolicyHash: data?.schemaHash ?? null,
      });
      if (artifact.inlineContent !== null && artifact.inlineContent !== undefined) {
        triggerBlobDownload(
          artifact.inlineContent,
          artifact.contentType,
          artifact.filename,
        );
      }
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleDrillDown = async (widgetId: string, level: string) => {
    if (!data) {
      return;
    }
    setMutationError(null);
    try {
      const plan = await drilldownDashboardV2(apiBaseUrl, token, {
        dashboardId: data.dashboardId,
        widgetId,
        level,
      });
      onOpenDrilldownPlan(plan);
      navigate("/workspace");
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const displayError = mutationError ?? errorMessage;

  return (
    <div data-testid="feature-dashboard">
      {displayError && (
        <p role="alert" data-testid="dashboard-error-alert">
          {displayError}
        </p>
      )}
      <Dashboard
        view={data}
        onDrillDown={(widgetId, level) => void handleDrillDown(widgetId, level)}
        onExportCsv={(dashboardId) => void handleExport(dashboardId, "csv")}
        onExportPdf={(dashboardId) => void handleExport(dashboardId, "pdf")}
      />
    </div>
  );
}
