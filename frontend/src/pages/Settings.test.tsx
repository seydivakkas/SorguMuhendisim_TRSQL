import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Settings } from "./Settings";
import type { SettingsView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Settings & Offline Deployment UI (V2/F11.16)", () => {
  it("V2-T-F11.16-01: approves release when 30 offline scenarios, wheels, models, & rollback pass", () => {
    const onApprove = vi.fn();
    const onRollback = vi.fn();
    const view: SettingsView = {
      releaseId: "rc-2.0.0",
      version: "2.0.0",
      offlineModeEnforced: true,
      wheelsVerified: true,
      modelsVerified: true,
      externalNetworkCalls: 0,
      securityGatePassed: true,
      scenariosPassed: 30,
      scenariosTotal: 30,
      rollbackTag: "v1.0.0-stable",
      highContrastEnabled: false,
      isSyntheticFixture: true,
    };

    render(
      <Settings view={view} onApproveRelease={onApprove} onTriggerRollback={onRollback} />,
    );

    const releaseBtn = screen.getByTestId("settings-release-btn");
    expect(releaseBtn).toBeEnabled();
    fireEvent.click(releaseBtn);
    expect(onApprove).toHaveBeenCalledWith("rc-2.0.0");

    fireEvent.click(screen.getByTestId("settings-rollback-btn"));
    expect(onRollback).toHaveBeenCalledWith("v1.0.0-stable");
  });

  it("V2-T-F11.16-02: blocks release on missing asset, external network call, or failed security gate", () => {
    const onApprove = vi.fn();
    const view: SettingsView = {
      releaseId: "rc-bad",
      version: "2.0.0",
      offlineModeEnforced: true,
      wheelsVerified: false,
      modelsVerified: true,
      externalNetworkCalls: 1,
      securityGatePassed: false,
      scenariosPassed: 28,
      scenariosTotal: 30,
      rollbackTag: "v1.0.0-stable",
      highContrastEnabled: false,
    };

    render(<Settings view={view} onApproveRelease={onApprove} />);

    expect(screen.getByTestId("settings-release-btn")).toBeDisabled();
    expect(screen.getByTestId("settings-release-blocked")).toHaveTextContent("Dış ağ");
    expect(onApprove).not.toHaveBeenCalled();
  });
});
