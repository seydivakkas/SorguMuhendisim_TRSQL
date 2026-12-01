import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Security } from "./Security";
import type { PolicyView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Security & Roles UI (V2/F11.10)", () => {
  it("V2-T-F11.10-01: allows admin to submit policy row cap updates cleanly", () => {
    const onUpdate = vi.fn();
    const view: PolicyView = {
      isAdmin: true,
      isSyntheticFixture: true,
      serverAuthoritativeNotice: "Tüm RBAC/ABAC kararları sunucuda yeniden doğrulanır.",
      roles: [
        {
          roleName: "analyst",
          allowedTables: ["sales.orders"],
          deniedColumns: ["sales.orders.secret_margin"],
          maxRows: 500,
        },
      ],
      pairedScenarios: [
        {
          caseId: "ENT-062",
          question: "Bölüme göre toplam tutar nedir?",
          authorizedVerdict: "approved",
          unauthorizedVerdict: "rejected",
        },
      ],
    };

    render(<Security view={view} onUpdateRoleMaxRows={onUpdate} />);

    expect(screen.getByTestId("role-card-analyst")).toHaveTextContent("Max Satır: 500");
    fireEvent.change(screen.getByTestId("max-rows-input"), { target: { value: "250" } });
    fireEvent.submit(screen.getByTestId("role-policy-form"));

    expect(onUpdate).toHaveBeenCalledWith("analyst", 250);
    expect(screen.getByTestId("paired-case-ENT-062")).toHaveTextContent("rejected");
  });

  it("V2-T-F11.10-02: non-admin view blocks mutations and surfaces authoritative server enforcement", () => {
    const onUpdate = vi.fn();
    const view: PolicyView = {
      isAdmin: false,
      serverAuthoritativeNotice: "Sunucu politikası tek otoritedir.",
      roles: [
        {
          roleName: "viewer",
          allowedTables: ["public.metrics"],
          deniedColumns: [],
          maxRows: 100,
        },
      ],
      pairedScenarios: [],
    };

    render(<Security view={view} onUpdateRoleMaxRows={onUpdate} />);

    expect(screen.queryByTestId("role-policy-form")).not.toBeInTheDocument();
    expect(screen.getByTestId("readonly-policy-note")).toHaveTextContent(
      "UI gizlemesi güvenlik kontrolü değildir",
    );
    expect(onUpdate).not.toHaveBeenCalled();
  });
});
