import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Dashboard } from "./Dashboard";
import type { DashboardView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Analytical Dashboard UI (V2/F11.14)", () => {
  it("V2-T-F11.14-01: renders deterministic KPI, chart series, provenance, drill, and export", () => {
    const onDrill = vi.fn();
    const onCsv = vi.fn();
    const view: DashboardView = {
      dashboardId: "dash-sales",
      title: "Satış Analitik Özeti",
      version: 2,
      planHash: "a".repeat(64),
      schemaHash: "b".repeat(64),
      canExport: true,
      isSyntheticFixture: true,
      kpis: [
        {
          metricId: "net_sales",
          name: "Net Satış",
          version: 2,
          formattedValue: "1.250.000,75",
          unit: "TRY",
          targetReference: "Q2-2026 Budget v1",
        },
      ],
      widgets: [
        {
          widgetId: "w-trend",
          title: "Aylık Trend",
          chartKind: "line",
          labels: ["2026-01", "2026-02"],
          values: [500000, 750000],
          truncated: false,
          grandTotalLabel: "1.250.000,00 TRY",
          partialTotalLabel: null,
          drillableLevel: "city",
        },
      ],
    };

    render(<Dashboard view={view} onDrillDown={onDrill} onExportCsv={onCsv} />);

    expect(screen.getByTestId("dash-kpi-net_sales")).toHaveTextContent("1.250.000,75 TRY");
    expect(screen.getByTestId("widget-total-w-trend")).toHaveTextContent("Tam Toplam");
    fireEvent.click(screen.getByTestId("widget-drill-w-trend"));
    expect(onDrill).toHaveBeenCalledWith("w-trend", "city");
    fireEvent.click(screen.getByTestId("dashboard-export-csv-btn"));
    expect(onCsv).toHaveBeenCalledWith("dash-sales");
  });

  it("V2-T-F11.14-02: never displays partial truncated result as full total", () => {
    const view: DashboardView = {
      dashboardId: "dash-trunc",
      title: "Kesilmiş Özet",
      version: 1,
      planHash: "a".repeat(64),
      schemaHash: "b".repeat(64),
      canExport: false,
      kpis: [],
      widgets: [
        {
          widgetId: "w-part",
          title: "Şehir Dağılımı",
          chartKind: "bar",
          labels: ["Ankara"],
          values: [100],
          truncated: true,
          grandTotalLabel: "100,00 TRY",
          partialTotalLabel: "100,00 TRY",
        },
      ],
    };

    render(<Dashboard view={view} />);

    expect(screen.getByTestId("widget-truncation-w-part")).toHaveTextContent("Kısmi Sonuç");
    expect(screen.queryByTestId("widget-total-w-part")).toBeNull();
    expect(screen.getByTestId("dashboard-export-csv-btn")).toBeDisabled();
  });
});
