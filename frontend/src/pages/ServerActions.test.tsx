import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Dashboard } from "./Dashboard";
import { Metrics } from "./Metrics";
import { QueryWorkspace } from "./QueryWorkspace";
import type { DashboardView, MetricView, QueryWorkspaceState } from "../types/contracts";

// UI-A08 / UI-S39 (linked to V2-T-F11.02-02, V2-T-F11.08-02, V2-T-F11.14-02, V2-T-F11.16-02):
// a page may only claim success after the server confirmed it, and actions without a
// backend callback are visibly disabled.

afterEach(() => {
  cleanup();
});

const PREVIEW: QueryWorkspaceState = {
  stage: "preview_ready",
  question: "Aylık net satış?",
  connectionId: "erp_onprem",
  approvalTokenId: null,
  planHash: "a".repeat(64),
  scopeHash: "b".repeat(64),
  isStale: false,
  rejectionReason: null,
  isSyntheticFixture: true,
  outcome: null,
};

const APPROVED: QueryWorkspaceState = { ...PREVIEW, stage: "approved", approvalTokenId: "tok-1" };

const METRICS: MetricView = {
  canActivateMetric: true,
  isSyntheticFixture: true,
  metrics: [
    {
      metricId: "net_sales",
      name: "Net Satış",
      version: 2,
      status: "approved",
      formulaText: "SUM(amount - discount)",
      previousVersionFormula: undefined,
      grain: ["sales.orders.city"],
      lineageSources: ["sales.orders.amount"],
    },
  ],
};

function deferred(): { promise: Promise<void>; resolve: () => void; reject: () => void } {
  let resolve: () => void = () => undefined;
  let reject: () => void = () => undefined;
  const promise = new Promise<void>((res, rej) => {
    resolve = res;
    reject = () => rej(new Error("server rejected"));
  });
  return { promise, resolve, reject };
}

describe("server-confirmed actions", () => {
  it("does not claim approval before the server answers", async () => {
    const pending = deferred();
    render(<QueryWorkspace state={PREVIEW} onApprovePlan={() => pending.promise} onExecuteApproved={vi.fn()} />);
    fireEvent.click(screen.getByTestId("workspace-approve-btn"));
    const note = screen.getByTestId("workspace-status-note");
    expect(note).toHaveAttribute("data-phase", "pending");
    expect(note).not.toHaveTextContent("sunucuda onaylandı");
    expect(screen.getByTestId("workspace-approve-btn")).toBeDisabled();

    pending.resolve();
    await waitFor(() => expect(screen.getByTestId("workspace-status-note")).toHaveAttribute("data-phase", "confirmed"));
    expect(screen.getByTestId("workspace-status-note")).toHaveTextContent("sunucuda onaylandı");
  });

  it("shows a failure, not success, when the server rejects", async () => {
    const pending = deferred();
    render(<QueryWorkspace state={APPROVED} onApprovePlan={vi.fn()} onExecuteApproved={() => pending.promise} />);
    fireEvent.click(screen.getByTestId("workspace-execute-btn"));
    pending.reject();
    await waitFor(() => expect(screen.getByTestId("workspace-status-note")).toHaveAttribute("data-phase", "failed"));
    expect(screen.getByTestId("workspace-status-note")).not.toHaveTextContent("yürüttü");
  });

  it("blocks a double click while an execution is in flight", () => {
    const pending = deferred();
    const onExecute = vi.fn(() => pending.promise);
    render(<QueryWorkspace state={APPROVED} onApprovePlan={vi.fn()} onExecuteApproved={onExecute} />);
    const btn = screen.getByTestId("workspace-execute-btn");
    fireEvent.click(btn);
    fireEvent.click(btn);
    expect(onExecute).toHaveBeenCalledTimes(1);
  });

  it("keeps a void callback in the pending state forever (no inferred success)", () => {
    render(<QueryWorkspace state={PREVIEW} onApprovePlan={vi.fn()} onExecuteApproved={vi.fn()} />);
    fireEvent.click(screen.getByTestId("workspace-approve-btn"));
    expect(screen.getByTestId("workspace-status-note")).toHaveAttribute("data-phase", "pending");
  });

  it("disables approval and execution without backend callbacks", () => {
    render(<QueryWorkspace state={PREVIEW} />);
    expect(screen.getByTestId("workspace-approve-btn")).toBeDisabled();
    expect(screen.getByTestId("workspace-execute-btn")).toBeDisabled();
    expect(screen.getByTestId("workspace-unavailable-note")).toBeInTheDocument();
  });

  it("does not report a metric as activated before confirmation", () => {
    render(<Metrics view={METRICS} onActivateMetric={vi.fn()} />);
    fireEvent.click(screen.getByTestId("activate-metric-net_sales"));
    expect(screen.getByTestId("metrics-status")).not.toHaveTextContent("sunucuda etkinleştirildi");
    cleanup();
    render(<Metrics view={METRICS} />);
    expect(screen.getByTestId("activate-metric-net_sales")).toBeDisabled();
  });

  it("disables dashboard export without a server export callback", () => {
    const view: DashboardView = {
      dashboardId: "d-1",
      title: "Satış",
      version: 1,
      planHash: "c".repeat(64),
      schemaHash: "d".repeat(64),
      kpis: [],
      widgets: [],
      canExport: true,
      isSyntheticFixture: true,
    };
    render(<Dashboard view={view} />);
    expect(screen.getByTestId("dashboard-export-csv-btn")).toBeDisabled();
    expect(screen.getByTestId("dashboard-export-pdf-btn")).toBeDisabled();
  });
});
