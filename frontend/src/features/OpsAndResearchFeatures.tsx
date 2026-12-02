import { useState } from "react";
import {
  approveReleaseV2,
  cancelBenchmarkV2,
  fetchAuditV2,
  fetchBenchmarksV2,
  fetchComparisonV2,
  fetchReleaseSettingsV2,
  fetchRuntimeV2,
  fetchSecurityPoliciesV2,
  launchBenchmarkV2,
  rollbackReleaseV2,
  swapRuntimeProfileV2,
  updateRoleMaxRowsV2,
} from "../api/client";
import { Audit } from "../pages/Audit";
import { Benchmark } from "../pages/Benchmark";
import { Compare } from "../pages/Compare";
import { Runtime } from "../pages/Runtime";
import { Security } from "../pages/Security";
import { Settings } from "../pages/Settings";
import { useScope } from "../state/ScopeProvider";
import type {
  AuditView,
  BenchmarkRunMode,
  ComparisonView,
  ExperimentView,
  PolicyView,
  RuntimeView,
  SettingsView,
} from "../types/contracts";
import { formatMutationError, useScopedResource } from "./useScopedResource";

export function BenchmarkFeature() {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage, setData } = useScopedResource<ExperimentView>(
    "studio-benchmark",
    (signal) => fetchBenchmarksV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleLaunch = async (payload: {
    datasetId: string;
    profileId: string;
    mode: BenchmarkRunMode;
  }) => {
    setMutationError(null);
    try {
      const created = await launchBenchmarkV2(apiBaseUrl, token, payload);
      if (data) {
        const exists = data.previousRuns.some(
          (r) => r.runId === created.runId,
        );
        setData({
          ...data,
          previousRuns: exists
            ? data.previousRuns
            : [created, ...data.previousRuns],
        });
      }
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleCancel = async (runId: string) => {
    setMutationError(null);
    try {
      await cancelBenchmarkV2(apiBaseUrl, token, runId);
      if (data) {
        setData({
          ...data,
          previousRuns: data.previousRuns.map((r) =>
            r.runId === runId ? { ...r, status: "canceled" } : r,
          ),
        });
      }
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-benchmark">
      <Benchmark
        view={data}
        externalError={mutationError ?? errorMessage}
        onLaunchRun={(payload) => void handleLaunch(payload)}
        onCancelRun={(runId) => void handleCancel(runId)}
      />
    </div>
  );
}

export function CompareFeature() {
  const { apiBaseUrl, token, authStatus } = useScope();

  const { data, errorMessage } = useScopedResource<ComparisonView>(
    "studio-compare",
    (signal) => fetchComparisonV2(apiBaseUrl, token, undefined, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  return (
    <div data-testid="feature-compare">
      {errorMessage && (
        <p role="alert" data-testid="compare-error-alert">
          {errorMessage}
        </p>
      )}
      <Compare view={data} />
    </div>
  );
}

export function RuntimeFeature() {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage, setData } = useScopedResource<RuntimeView>(
    "studio-runtime",
    (signal) => fetchRuntimeV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleSwap = async (targetProfileId: string) => {
    setMutationError(null);
    try {
      const updated = await swapRuntimeProfileV2(apiBaseUrl, token, {
        targetProfileId,
        expectedLeaseId: data?.activeLease?.leaseId ?? null,
      });
      setData(updated);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-runtime">
      <Runtime
        runtime={data}
        externalError={mutationError ?? errorMessage}
        onRequestSwap={(profileId) => void handleSwap(profileId)}
      />
    </div>
  );
}

export function SecurityFeature() {
  const { apiBaseUrl, token, authStatus, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);

  const { data, errorMessage, refetch } = useScopedResource<PolicyView>(
    "studio-security",
    (signal) => fetchSecurityPoliciesV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleUpdateMaxRows = async (roleName: string, nextMaxRows: number) => {
    setMutationError(null);
    try {
      await updateRoleMaxRowsV2(apiBaseUrl, token, roleName, {
        maxRows: nextMaxRows,
        expectedPolicyRevision: data?.policyRevision ?? null,
      });
      refetch();
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-security">
      <Security
        view={data}
        externalError={mutationError ?? errorMessage}
        onUpdateRoleMaxRows={(roleName, nextMaxRows) =>
          void handleUpdateMaxRows(roleName, nextMaxRows)
        }
      />
    </div>
  );
}

export function AuditFeature() {
  const { apiBaseUrl, token, authStatus } = useScope();

  const { data, errorMessage } = useScopedResource<AuditView>(
    "studio-audit",
    (signal) => fetchAuditV2(apiBaseUrl, token, undefined, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  return (
    <div data-testid="feature-audit">
      {errorMessage && (
        <p role="alert" data-testid="audit-error-alert">
          {errorMessage}
        </p>
      )}
      <Audit view={data} />
    </div>
  );
}

export function SettingsFeature() {
  const { apiBaseUrl, token, authStatus, setHighContrast, logout } = useScope();
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [mutationStatus, setMutationStatus] = useState<string | null>(null);

  const { data, errorMessage } = useScopedResource<SettingsView>(
    "studio-settings",
    (signal) => fetchReleaseSettingsV2(apiBaseUrl, token, signal),
    [],
    { enabled: authStatus === "authenticated" },
  );

  const handleApproveRelease = async (releaseId: string) => {
    setMutationError(null);
    setMutationStatus(null);
    try {
      const resp = await approveReleaseV2(apiBaseUrl, token, { releaseId });
      setMutationStatus(`Sürüm onaylandı: ${resp.releaseId} (${resp.status})`);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  const handleRollback = async (rollbackTag: string) => {
    setMutationError(null);
    setMutationStatus(null);
    try {
      const resp = await rollbackReleaseV2(apiBaseUrl, token, { rollbackTag });
      setMutationStatus(`Geri dönüş tamamlandı: ${resp.activeTag}`);
    } catch (err) {
      setMutationError(formatMutationError(err, logout));
    }
  };

  return (
    <div data-testid="feature-settings">
      <Settings
        view={data}
        externalError={mutationError ?? errorMessage}
        externalStatus={mutationStatus}
        onToggleContrast={(enabled) => setHighContrast(enabled)}
        onApproveRelease={(releaseId) => void handleApproveRelease(releaseId)}
        onTriggerRollback={(rollbackTag) => void handleRollback(rollbackTag)}
      />
    </div>
  );
}
