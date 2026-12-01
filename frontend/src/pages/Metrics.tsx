import { type ServerActionResult, useServerAction } from "../utils/serverAction";
import type { MetricItemView, MetricView } from "../types/contracts";

interface MetricsProps {
  readonly view: MetricView | null;
  readonly onActivateMetric?: (metricId: string, version: number) => ServerActionResult;
}

export function Metrics({ view, onActivateMetric }: MetricsProps) {
  const { note, inFlight, run, setLocalNote } = useServerAction();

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
      setLocalNote({ phase: "failed", text: "Metrik etkinleştirme yetkiniz yok." });
      return;
    }
    if (metric.status !== "approved") {
      setLocalNote({ phase: "failed", text: "Onaysız (draft/review) metrik sürümü etkinleştirilemez." });
      return;
    }
    if (!onActivateMetric || inFlight) {
      return;
    }
    const label = `${metric.metricId}@v${metric.version}`;
    run(() => onActivateMetric(metric.metricId, metric.version), {
      pending: `Metrik etkinleştirme isteği gönderildi: ${label}. Sunucu yanıtı bekleniyor.`,
      confirmed: `Metrik sunucuda etkinleştirildi: ${label}.`,
    });
  };

  return (
    <section className="metrics-panel" aria-label="KPI ve Metrik Yönetimi" role="region">
      <header className="metrics-header">
        <h2>KPI ve Metrik Yönetimi</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

{note && (
        <p role={note.phase === "failed" ? "alert" : "status"} data-testid="metrics-status" data-phase={note.phase}>
          {note.text}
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
                disabled={!canActivate || !onActivateMetric || inFlight}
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
