import { useState } from "react";
import type { BenchmarkRunMode, ExperimentView } from "../types/contracts";

interface BenchmarkProps {
  readonly view: ExperimentView | null;
  readonly onLaunchRun?: (payload: {
    datasetId: string;
    profileId: string;
    mode: BenchmarkRunMode;
  }) => void;
}

export function Benchmark({ view, onLaunchRun }: BenchmarkProps) {
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    view?.availableDatasets[0]?.datasetId ?? "",
  );
  const [selectedProfileId, setSelectedProfileId] = useState<string>(
    view?.availableProfiles[0] ?? "",
  );
  const [mode, setMode] = useState<BenchmarkRunMode>("synthetic_dry_run");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  if (!view) {
    return (
      <section className="benchmark-panel" aria-label="Benchmark Laboratuvarı" role="region">
        <h2>Benchmark Laboratuvarı</h2>
        <p data-testid="benchmark-empty">Deney yapılandırması yok</p>
      </section>
    );
  }

  const dataset = view.availableDatasets.find((d) => d.datasetId === selectedDatasetId) ?? null;

  const validateLaunch = (): { ok: boolean; reason: string | null } => {
    if (!view.splitManifestReady) {
      return { ok: false, reason: "Split manifesti doğrulanmadan deney başlatılamaz." };
    }
    if (!dataset || !selectedProfileId) {
      return { ok: false, reason: "Veri seti ve model profili seçilmelidir." };
    }
    if (dataset.splitRole === "holdout" && mode === "synthetic_dry_run") {
      return {
        ok: false,
        reason: "Holdout ayrımı üzerinde deneysel ayar/dry-run koşusu başlatılamaz (sızıntı koruması).",
      };
    }
    if (dataset.splitRole === "holdout" && !view.finalGpuGateApproved) {
      return {
        ok: false,
        reason: "Holdout çalıştırması yalnız final G9 onayı ile yapılabilir.",
      };
    }
    if (mode === "real_gpu_eval" && !view.finalGpuGateApproved) {
      return {
        ok: false,
        reason: "G9 final GPU kapısı onayı olmadan gerçek GPU koşusu erken başlatılamaz.",
      };
    }
    return { ok: true, reason: null };
  };

  const guard = validateLaunch();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const check = validateLaunch();
    if (!check.ok || !dataset) {
      setStatusMessage(check.reason ?? "Geçersiz benchmark yapılandırması.");
      return;
    }
    setStatusMessage(`Deney kuyruğa alındı: ${dataset.datasetId} (${mode})`);
    onLaunchRun?.({
      datasetId: dataset.datasetId,
      profileId: selectedProfileId,
      mode,
    });
  };

  return (
    <section className="benchmark-panel" aria-label="Benchmark Laboratuvarı" role="region">
      <header className="benchmark-header">
        <h2>Benchmark Laboratuvarı</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

      <form onSubmit={handleSubmit} data-testid="benchmark-launch-form">
        <select
          aria-label="Veri Seti"
          value={selectedDatasetId}
          onChange={(e) => setSelectedDatasetId(e.target.value)}
          data-testid="benchmark-dataset-select"
        >
          {view.availableDatasets.map((d) => (
            <option key={d.datasetId} value={d.datasetId}>
              {d.datasetId} [{d.splitRole}] ({d.sampleCount})
            </option>
          ))}
        </select>

        <select
          aria-label="Model Profili"
          value={selectedProfileId}
          onChange={(e) => setSelectedProfileId(e.target.value)}
          data-testid="benchmark-profile-select"
        >
          {view.availableProfiles.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>

        <select
          aria-label="Çalışma Modu"
          value={mode}
          onChange={(e) => setMode(e.target.value as BenchmarkRunMode)}
          data-testid="benchmark-mode-select"
        >
          <option value="synthetic_dry_run">synthetic_dry_run</option>
          <option value="real_gpu_eval">real_gpu_eval</option>
        </select>

        <button type="submit" disabled={!guard.ok} data-testid="benchmark-launch-btn">
          Deneyi Başlat
        </button>
      </form>

      {guard.reason && (
        <p role="alert" data-testid="benchmark-guard-message">
          {guard.reason}
        </p>
      )}
      {statusMessage && <p data-testid="benchmark-status">{statusMessage}</p>}

      <ul className="benchmark-history" data-testid="benchmark-history-list">
        {view.previousRuns.map((run) => (
          <li key={run.runId} data-testid={`run-row-${run.runId}`}>
            {run.datasetId} · {run.profileId} · {run.mode} · EX:{" "}
            {run.exRate === null ? "Ölçüm yok" : `${(run.exRate * 100).toFixed(1)}%`}
          </li>
        ))}
      </ul>
    </section>
  );
}
