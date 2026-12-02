import type { DashboardView } from "../types/contracts";

interface DashboardProps {
  readonly view: DashboardView | null;
  readonly onDrillDown?: (widgetId: string, level: string) => void;
  readonly onExportCsv?: (dashboardId: string) => void;
  readonly onExportPdf?: (dashboardId: string) => void;
}

export function Dashboard({
  view,
  onDrillDown,
  onExportCsv,
  onExportPdf,
}: DashboardProps) {
  if (!view) {
    return (
      <section className="dashboard-panel" aria-label="Analitik Dashboard" role="region">
        <h2>Analitik Dashboard</h2>
        <p data-testid="dashboard-empty">Kayıtlı dashboard seçilmedi</p>
      </section>
    );
  }

  const hasTruncatedWidget = view.widgets.some((w) => w.truncated);

  return (
    <section className="dashboard-panel" aria-label="Analitik Dashboard" role="region">
      <div className="dashboard-header">
        <h2>
          {view.title} (v{view.version})
        </h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <p data-testid="dashboard-provenance">
        Kaynak İzi · Plan: <code>{view.planHash.slice(0, 12)}…</code> · Şema:{" "}
        <code>{view.schemaHash.slice(0, 12)}…</code>
      </p>

      <div className="dashboard-kpis" data-testid="dashboard-kpis">
        {view.kpis.map((kpi) => (
          <article key={`${kpi.metricId}-v${kpi.version}`} data-testid={`dash-kpi-${kpi.metricId}`}>
            <strong>
              {kpi.name} (v{kpi.version})
            </strong>
            <span>
              {" "}
              · {kpi.formattedValue} {kpi.unit}
            </span>
            {kpi.targetReference ? (
              <span> · Hedef Kaynağı: {kpi.targetReference}</span>
            ) : (
              <span> · Hedef tanımsız</span>
            )}
          </article>
        ))}
      </div>

      <div className="dashboard-widgets" data-testid="dashboard-widgets">
        {view.widgets.map((w) => (
          <article key={w.widgetId} data-testid={`dash-widget-${w.widgetId}`}>
            <h3>
              {w.title} ({w.chartKind})
            </h3>
            {w.truncated ? (
              <p role="alert" data-testid={`widget-truncation-${w.widgetId}`}>
                Kısmi Sonuç (Satır Sınırı): Tam toplam gösterilemez
                {w.partialTotalLabel ? ` · Kısmi Toplam: ${w.partialTotalLabel}` : ""}.
              </p>
            ) : (
              w.grandTotalLabel && (
                <p data-testid={`widget-total-${w.widgetId}`}>
                  Tam Toplam: {w.grandTotalLabel}
                </p>
              )
            )}
            <ul>
              {w.labels.map((lbl, idx) => (
                <li key={lbl}>
                  {lbl}: {w.values[idx]}
                </li>
              ))}
            </ul>
            {w.drillableLevel && (
              <button
                type="button"
                data-testid={`widget-drill-${w.widgetId}`}
                onClick={() => onDrillDown?.(w.widgetId, w.drillableLevel as string)}
              >
                Detaya İn ({w.drillableLevel})
              </button>
            )}
          </article>
        ))}
      </div>

      <div className="dashboard-export-actions">
        <button
          type="button"
          data-testid="dashboard-export-csv-btn"
          disabled={!view.canExport || hasTruncatedWidget}
          onClick={() => onExportCsv?.(view.dashboardId)}
        >
          CSV İndir
        </button>
        <button
          type="button"
          data-testid="dashboard-export-pdf-btn"
          disabled={!view.canExport || hasTruncatedWidget}
          onClick={() => onExportPdf?.(view.dashboardId)}
        >
          PDF İndir
        </button>
      </div>
    </section>
  );
}
