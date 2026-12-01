import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { History } from "./History";
import type { HistoryView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Query History UI (V2/F11.15)", () => {
  it("V2-T-F11.15-01: reloads authorized scoped history items cleanly", () => {
    const onReload = vi.fn();
    const view: HistoryView = {
      currentTenantId: "tenant-acme",
      currentUserId: "u-1",
      sessionActive: true,
      roleRevoked: false,
      isSyntheticFixture: true,
      items: [
        {
          requestId: "req-1",
          tenantId: "tenant-acme",
          userId: "u-1",
          question: "Ankara net satış toplamı",
          connectionId: "erp_onprem",
          planHash: "a".repeat(64),
          executedAt: "2026-05-01T10:00:00Z",
          expiresAt: "2026-05-01T12:00:00Z",
          isExpired: false,
        },
        {
          requestId: "req-foreign",
          tenantId: "tenant-other",
          userId: "u-2",
          question: "Gizli kiracı sorgusu",
          connectionId: "erp_other",
          planHash: "b".repeat(64),
          executedAt: "2026-05-01T10:01:00Z",
          expiresAt: "2026-05-01T12:00:00Z",
          isExpired: false,
        },
      ],
    };

    render(<History view={view} onReloadItem={onReload} />);

    expect(screen.getByTestId("history-item-req-1")).toBeInTheDocument();
    expect(screen.queryByTestId("history-item-req-foreign")).toBeNull();
    fireEvent.click(screen.getByTestId("history-reload-req-1"));
    expect(onReload).toHaveBeenCalledTimes(1);
  });

  it("V2-T-F11.15-02: logout or role revocation purges cached history immediately", () => {
    const onLogout = vi.fn();
    const view: HistoryView = {
      currentTenantId: "tenant-acme",
      currentUserId: "u-1",
      sessionActive: true,
      roleRevoked: false,
      items: [
        {
          requestId: "req-1",
          tenantId: "tenant-acme",
          userId: "u-1",
          question: "Ankara net satış toplamı",
          connectionId: "erp_onprem",
          planHash: "a".repeat(64),
          executedAt: "2026-05-01T10:00:00Z",
          expiresAt: "2026-05-01T12:00:00Z",
        },
      ],
    };

    render(<History view={view} onLogout={onLogout} />);
    fireEvent.click(screen.getByTestId("history-logout-btn"));
    expect(onLogout).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("history-item-req-1")).toBeNull();
    expect(screen.getByTestId("history-cache-cleared")).toBeInTheDocument();

    cleanup();

    render(<History view={{ ...view, roleRevoked: true }} />);
    expect(screen.queryByTestId("history-item-req-1")).toBeNull();
    expect(screen.getByTestId("history-cache-cleared")).toBeInTheDocument();
  });
});
