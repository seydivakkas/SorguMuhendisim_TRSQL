import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Audit } from "./Audit";
import type { AuditView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Audit & Observability UI (V2/F11.13)", () => {
  it("V2-T-F11.13-01: renders chronological request timeline and stage filter", () => {
    const view: AuditView = {
      currentTenantId: "tenant-acme",
      canViewGlobalMetrics: true,
      globalRequestsTotal: 15,
      globalSecurityViolationsTotal: 1,
      isSyntheticFixture: true,
      events: [
        {
          eventId: "ev-1",
          requestId: "req-101",
          tenantId: "tenant-acme",
          stage: "L1_AUTH",
          status: "ok",
          timestamp: "2026-05-01T10:00:00Z",
          sanitizedDetail: "Yetki doğrulandı.",
        },
        {
          eventId: "ev-2",
          requestId: "req-101",
          tenantId: "tenant-acme",
          stage: "L6_VALIDATOR",
          status: "approved",
          timestamp: "2026-05-01T10:00:01Z",
          sanitizedDetail: "8 güvenlik kontrolü geçti.",
        },
      ],
    };

    render(<Audit view={view} />);

    expect(screen.getByTestId("audit-global-metrics")).toHaveTextContent("Toplam İstek: 15");
    expect(screen.getByTestId("audit-event-ev-1")).toHaveTextContent("L1_AUTH");
    expect(screen.getByTestId("audit-event-ev-2")).toHaveTextContent("L6_VALIDATOR");

    fireEvent.change(screen.getByTestId("audit-stage-filter"), {
      target: { value: "L6_VALIDATOR" },
    });
    expect(screen.queryByTestId("audit-event-ev-1")).toBeNull();
    expect(screen.getByTestId("audit-event-ev-2")).toBeInTheDocument();
  });

  it("V2-T-F11.13-02: suppresses cross-tenant events, raw prompts, and admin-only telemetry", () => {
    const view: AuditView = {
      currentTenantId: "tenant-acme",
      canViewGlobalMetrics: false,
      globalRequestsTotal: 999,
      globalSecurityViolationsTotal: 42,
      events: [
        {
          eventId: "ev-self",
          requestId: "req-102",
          tenantId: "tenant-acme",
          stage: "L5_PROMPT",
          status: "ok",
          timestamp: "2026-05-01T10:01:00Z",
          sanitizedDetail: "RAW SECRET PROMPT LEAK",
          containsRawPrompt: true,
        },
        {
          eventId: "ev-foreign",
          requestId: "req-999",
          tenantId: "tenant-other",
          stage: "L7_EXECUTION",
          status: "ok",
          timestamp: "2026-05-01T10:01:02Z",
          sanitizedDetail: "Foreign tenant confidential metric",
        },
      ],
    };

    render(<Audit view={view} />);

    expect(screen.queryByTestId("audit-event-ev-foreign")).toBeNull();
    expect(screen.queryByText(/Foreign tenant confidential/i)).toBeNull();
    expect(screen.queryByText(/RAW SECRET PROMPT LEAK/i)).toBeNull();
    expect(screen.getByTestId("audit-event-ev-self")).toHaveTextContent("maskelendi");
    expect(screen.queryByTestId("audit-global-metrics")).toBeNull();
    expect(screen.getByTestId("audit-global-restricted")).toBeInTheDocument();
  });
});
