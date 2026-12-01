import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Benchmark } from "./Benchmark";
import type { ExperimentView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Benchmark Lab UI (V2/F11.11)", () => {
  it("V2-T-F11.11-01: validates config and launches synthetic dry-run on dev split cleanly", () => {
    const onLaunch = vi.fn();
    const view: ExperimentView = {
      splitManifestReady: true,
      finalGpuGateApproved: false,
      isSyntheticFixture: true,
      availableDatasets: [
        { datasetId: "trsql_dev_v2", splitRole: "dev", sampleCount: 120 },
        { datasetId: "trsql_holdout_v2", splitRole: "holdout", sampleCount: 250 },
      ],
      availableProfiles: ["xiyansql-fast", "hati-enterprise"],
      previousRuns: [
        {
          runId: "run-0",
          mode: "synthetic_dry_run",
          datasetId: "trsql_dev_v2",
          profileId: "xiyansql-fast",
          exRate: null,
        },
      ],
    };

    render(<Benchmark view={view} onLaunchRun={onLaunch} />);

    expect(screen.getByTestId("run-row-run-0")).toHaveTextContent("Ölçüm yok");
    const btn = screen.getByTestId("benchmark-launch-btn");
    expect(btn).not.toBeDisabled();

    fireEvent.submit(screen.getByTestId("benchmark-launch-form"));
    expect(onLaunch).toHaveBeenCalledWith({
      datasetId: "trsql_dev_v2",
      profileId: "xiyansql-fast",
      mode: "synthetic_dry_run",
    });
  });

  it("V2-T-F11.11-02: blocks holdout dry-run and real GPU runs before G9 approval", () => {
    const onLaunch = vi.fn();
    const view: ExperimentView = {
      splitManifestReady: true,
      finalGpuGateApproved: false,
      availableDatasets: [
        { datasetId: "trsql_dev_v2", splitRole: "dev", sampleCount: 120 },
        { datasetId: "trsql_holdout_v2", splitRole: "holdout", sampleCount: 250 },
      ],
      availableProfiles: ["hati-enterprise"],
      previousRuns: [],
    };

    render(<Benchmark view={view} onLaunchRun={onLaunch} />);

    // Switching dataset to holdout blocks launch
    fireEvent.change(screen.getByTestId("benchmark-dataset-select"), {
      target: { value: "trsql_holdout_v2" },
    });
    expect(screen.getByTestId("benchmark-launch-btn")).toBeDisabled();
    expect(screen.getByTestId("benchmark-guard-message")).toHaveTextContent("Holdout ayrımı");

    // Switching back to dev, choosing real_gpu_eval without G9 approval blocks launch
    fireEvent.change(screen.getByTestId("benchmark-dataset-select"), {
      target: { value: "trsql_dev_v2" },
    });
    fireEvent.change(screen.getByTestId("benchmark-mode-select"), {
      target: { value: "real_gpu_eval" },
    });
    expect(screen.getByTestId("benchmark-launch-btn")).toBeDisabled();
    expect(screen.getByTestId("benchmark-guard-message")).toHaveTextContent("G9 final GPU kapısı");
    expect(onLaunch).not.toHaveBeenCalled();
  });
});
