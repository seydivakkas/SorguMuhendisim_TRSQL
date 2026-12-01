import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Metrics } from "./Metrics";
import type { MetricView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Metrics & KPI UI (V2/F11.08)", () => {
  it("V2-T-F11.08-01: displays formula version diff, grain, and activates approved metric", () => {
    const onActivate = vi.fn();
    const view: MetricView = {
      canActivateMetric: true,
      isSyntheticFixture: true,
      metrics: [
        {
          metricId: "net_sales",
          name: "Net Satış",
          version: 2,
          status: "approved",
          formulaText: "SUM(amount - discount)",
          previousVersionFormula: "SUM(amount)",
          grain: ["sales.orders.city"],
          lineageSources: ["sales.orders.amount", "excl_cancel@v1", "net_sales@v2"],
        },
      ],
    };

    render(<Metrics view={view} onActivateMetric={onActivate} />);

    expect(screen.getByTestId("metric-diff-net_sales")).toHaveTextContent(
      "SUM(amount) → SUM(amount - discount)",
    );
    fireEvent.click(screen.getByTestId("activate-metric-net_sales"));
    expect(onActivate).toHaveBeenCalledWith("net_sales", 2);
  });

  it("V2-T-F11.08-02: prevents activating draft or unapproved metrics", () => {
    const onActivate = vi.fn();
    const view: MetricView = {
      canActivateMetric: true,
      metrics: [
        {
          metricId: "draft_margin",
          name: "Taslak Marj",
          version: 1,
          status: "draft",
          formulaText: "SUM(margin)",
          grain: ["sales.orders.id"],
          lineageSources: ["sales.orders.margin"],
        },
      ],
    };

    render(<Metrics view={view} onActivateMetric={onActivate} />);

    expect(screen.getByTestId("activate-metric-draft_margin")).toBeDisabled();
    expect(onActivate).not.toHaveBeenCalled();
  });
});
