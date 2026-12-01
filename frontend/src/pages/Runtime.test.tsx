import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Runtime } from "./Runtime";
import type { RuntimeView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Runtime panel (V2/F11.09)", () => {
  it("V2-T-F11.09-01: allows authorized profile swap when lease is free and within 8GB budget", () => {
    const onSwap = vi.fn();
    const view: RuntimeView = {
      activeProfileId: "xiyansql-fast",
      availableProfiles: [
        {
          profileId: "xiyansql-fast",
          displayName: "XiYanSQL 3B Fast",
          estimatedVramMib: 2800,
          licenseCompliant: true,
        },
        {
          profileId: "hati-enterprise",
          displayName: "Hati Enterprise 9B",
          estimatedVramMib: 6400,
          licenseCompliant: true,
        },
      ],
      vramBudgetMib: 8192,
      processVramMib: 2650,
      deviceVramMib: 8192,
      queueDepth: 0,
      activeLease: null,
      canSwapModel: true,
      isSyntheticFixture: true,
    };

    render(<Runtime runtime={view} onRequestSwap={onSwap} />);

    expect(screen.getByTestId("runtime-active-profile")).toHaveTextContent("xiyansql-fast");
    expect(screen.getByTestId("runtime-process-vram")).toHaveTextContent("2650 MiB");
    expect(screen.getByTestId("swap-btn-xiyansql-fast")).toBeDisabled();

    fireEvent.click(screen.getByTestId("swap-btn-hati-enterprise"));
    expect(onSwap).toHaveBeenCalledWith("hati-enterprise");
    expect(screen.getByTestId("runtime-status-message")).toHaveTextContent("Hati Enterprise 9B");
  });

  it("V2-T-F11.09-02: prevents concurrent second model load under 8GB single-model residency", () => {
    const onSwap = vi.fn();
    const view: RuntimeView = {
      activeProfileId: "hati-enterprise",
      availableProfiles: [
        {
          profileId: "hati-enterprise",
          displayName: "Hati Enterprise 9B",
          estimatedVramMib: 6400,
          licenseCompliant: true,
        },
        {
          profileId: "xiyansql-fast",
          displayName: "XiYanSQL 3B Fast",
          estimatedVramMib: 2800,
          licenseCompliant: true,
        },
      ],
      vramBudgetMib: 8192,
      processVramMib: 6350,
      deviceVramMib: 8192,
      queueDepth: 1,
      activeLease: {
        leaseId: "lease-42",
        holderTenantId: "tenant-acme",
        activeModelId: "hati-enterprise",
      },
      canSwapModel: true,
    };

    render(<Runtime runtime={view} onRequestSwap={onSwap} />);

    const swapBtn = screen.getByTestId("swap-btn-xiyansql-fast");
    expect(swapBtn).toBeDisabled();
    expect(screen.getByTestId("guard-reason-xiyansql-fast")).toHaveTextContent(
      "8 GB tek-model sınırı",
    );
    expect(onSwap).not.toHaveBeenCalled();
  });
});
