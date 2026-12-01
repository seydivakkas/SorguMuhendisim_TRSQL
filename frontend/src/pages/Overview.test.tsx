import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { Overview } from "./Overview";
import type { HealthView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Overview panel (V2/F11.01)", () => {
  it("V2-T-F11.01-01: renders synthetic health fixture statuses and timestamp accurately", () => {
    const fixture: HealthView = {
      status: "ok",
      ready: true,
      queueDepth: 2,
      activeModelProfile: "hati-enterprise",
      databaseStatus: "ok",
      checkedAt: "2026-12-01T09:30:00Z",
      isSyntheticFixture: true,
      components: [
        { name: "database", status: "ok", message: "salt okunur" },
        { name: "model", status: "ok", message: "hati-glint-sql-9b" },
      ],
    };

    render(<Overview health={fixture} />);

    expect(screen.getByText("Sentetik Test Verisi")).toBeInTheDocument();
    expect(screen.getByTestId("overview-readiness")).toHaveTextContent("Hazır");
    expect(screen.getByTestId("overview-queue")).toHaveTextContent("2");
    expect(screen.getByTestId("overview-model")).toHaveTextContent("hati-enterprise");
    expect(screen.getByTestId("overview-db")).toHaveTextContent("Hazır");
    expect(screen.getByTestId("overview-checked-at")).not.toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("component-database")).toHaveTextContent("database: Hazır");
  });

  it("V2-T-F11.01-02: never renders missing telemetry as 0 or online/ready", () => {
    const missingFixture: HealthView = {
      status: null,
      ready: null,
      queueDepth: null,
      activeModelProfile: null,
      databaseStatus: null,
      checkedAt: null,
      components: [],
    };

    render(<Overview health={missingFixture} />);

    expect(screen.getByTestId("overview-readiness")).toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("overview-readiness")).toHaveTextContent("Bilinmiyor");
    expect(screen.getByTestId("overview-queue")).toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("overview-queue")).not.toHaveTextContent("0");
    expect(screen.getByTestId("overview-model")).toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("overview-db")).toHaveTextContent("Bilinmiyor");
    expect(screen.getByTestId("overview-checked-at")).toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("overview-no-components")).toBeInTheDocument();

    cleanup();
    render(<Overview health={null} />);
    expect(screen.getByTestId("overview-readiness")).toHaveTextContent("Ölçüm yok");
    expect(screen.getByTestId("overview-queue")).toHaveTextContent("Ölçüm yok");
  });
});
