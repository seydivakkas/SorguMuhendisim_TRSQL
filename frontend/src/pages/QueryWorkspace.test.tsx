import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryWorkspace } from "./QueryWorkspace";
import { OutcomeStatus, type QueryWorkspaceState } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("QueryWorkspace UI (V2/F11.02)", () => {
  it("V2-T-F11.02-01: executes approved committed plan and renders report", () => {
    const onExecute = vi.fn();
    const state: QueryWorkspaceState = {
      stage: "approved",
      question: "Aylık net satış?",
      connectionId: "erp_onprem",
      approvalTokenId: "tok-123",
      planHash: "a".repeat(64),
      scopeHash: "b".repeat(64),
      isStale: false,
      rejectionReason: null,
      isSyntheticFixture: true,
      outcome: {
        request_id: "req-1",
        status: OutcomeStatus.ANSWERED,
        attempts: 1,
        report: {
          title: "Aylık Net Satış",
          summary: "Toplam 125.000,00 TL hesaplandı.",
          columns: ["net_sales"],
          rows: [[125000]],
          chart: { kind: "table", x: null, y: null },
          sql: 'SELECT SUM(amount) FROM "orders"',
          metrics_used: ["net_sales@v2"],
          truncated: false,
        },
        clarification: null,
        reason: null,
      },
    };

    render(<QueryWorkspace state={state} onExecuteApproved={onExecute} />);

    const execBtn = screen.getByTestId("workspace-execute-btn");
    expect(execBtn).toBeEnabled();
    fireEvent.click(execBtn);
    expect(onExecute).toHaveBeenCalledWith("tok-123");
    expect(screen.getByTestId("workspace-report")).toHaveTextContent("Aylık Net Satış");
  });

  it("V2-T-F11.02-02: blocks execution on rejected or stale plan", () => {
    const onExecute = vi.fn();
    const staleState: QueryWorkspaceState = {
      stage: "approved",
      question: "Aylık net satış?",
      connectionId: "erp_onprem",
      approvalTokenId: "tok-123",
      planHash: "a".repeat(64),
      scopeHash: "b".repeat(64),
      isStale: true,
      rejectionReason: null,
      outcome: null,
    };

    render(<QueryWorkspace state={staleState} onExecuteApproved={onExecute} />);
    expect(screen.getByTestId("workspace-execute-btn")).toBeDisabled();
    expect(onExecute).not.toHaveBeenCalled();

    cleanup();

    const rejectedState: QueryWorkspaceState = {
      ...staleState,
      stage: "rejected",
      isStale: false,
      rejectionReason: "Güvenlik ihlali nedeniyle reddedildi.",
    };
    render(<QueryWorkspace state={rejectedState} onExecuteApproved={onExecute} />);
    expect(screen.getByTestId("workspace-execute-btn")).toBeDisabled();
    expect(screen.getByTestId("workspace-blocked-banner")).toHaveTextContent("reddedildi");
  });
});
