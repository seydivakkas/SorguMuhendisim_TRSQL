import { useState } from "react";
import type { MetricItemView, MetricView } from "../types/contracts";

interface MetricsProps {
  readonly view: MetricView | null;
  readonly onActivateMetric?: (metricId: string, version: number) => void;
}

export function Metrics({ view, onActivateMetric }: MetricsProps) {
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  if (!view) {
    return (
      <section className="metrics-panel" aria-label="KPI ve Metrik Yönetimi" role="region">
        <h2>KPI ve Metrik Yönetimi</h2>
        <p data-testid="metrics-empty">Tanımlı metrik yok</p>
      </section>
    );
  }

  const handleActivate = (metric: MetricItemView) => {
    if (!view.canActivateMetric) {
      setStatusMessage("Metrik etkinleştirme yetkiniz yok.");
      return;
    }
    if (metric.status !== "approved") {
      setStatusMessage("Onaysız (draft/review) metrik sürümü etkinleştirilemez.");
      return;
    }
    setStatusMessage(`Metrik etkinleştirildi: ${metric.metricId}@v${metric.version}`);
    onActivateMetric?.(metric.metricId, metric.version);
  };

  return (
    <section className="metrics-panel" aria-label="KPI ve Metrik Yönetimi" role="region">
      <header className="metrics-header">
        <h2>KPI ve Metrik Yönetimi</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

      {statusMessage && (
        <p role="alert" data-testid="metrics-status">
          {statusMessage}
        </p>
      )}

      <ul className="metrics-list" data-testid="metrics-list">
        {view.metrics.map((m) => {
          const canActivate = view.canActivateMetric && m.status === "approved";
          return (
            <li key={`${m.metricId}-v${m.version}`} data-testid={`metric-card-${m.metricId}`}>
              <h3>
                {m.name} ({m.metricId} · v{m.version} · {m.status})
              </h3>
              <p data-testid={`metric-formula-${m.metricId}`}>Formül: {m.formulaText}</p>
              {m.previousVersionFormula && (
                <p data-testid={`metric-diff-${m.metricId}`}>
                  Sürüm Farkı: {m.previousVersionFormula} → {m.formulaText}
                </p>
              )}
              <p>Tane (Grain): {m.grain.join(", ")}</p>
              <p>Soy İzi (Lineage): {m.lineageSources.join(" → ")}</p>
              <button
                type="button"
                disabled={!canActivate}
                onClick={() => handleActivate(m)}
                data-testid={`activate-metric-${m.metricId}`}
              >
                Etkinleştir
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
