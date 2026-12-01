import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { Compare } from "./Compare";
import type { ComparisonView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Compare panel (V2/F11.12)", () => {
  it("V2-T-F11.12-01: renders paired EX delta cleanly on matching dataset, n, and splitScope", () => {
    const view: ComparisonView = {
      isSyntheticFixture: true,
      baseline: {
        runId: "run-v1",
        label: "XiYanSQL 3B Baseline",
        datasetName: "trsql_dev_v2",
        sampleSize: 150,
        splitScope: "pilot",
        exRate: 0.72,
        exDenominator: 150,
        ciLow: 0.65,
        ciHigh: 0.79,
        p95LatencyMs: 410,
        gitSha: "bee9cf22fc88",
      },
      candidate: {
        runId: "run-v2",
        label: "Hati Enterprise 9B",
        datasetName: "trsql_dev_v2",
        sampleSize: 150,
        splitScope: "pilot",
        exRate: 0.84,
        exDenominator: 150,
        ciLow: 0.78,
        ciHigh: 0.89,
        p95LatencyMs: 890,
        gitSha: "a1b2c3d4e5f6",
      },
    };

    render(<Compare view={view} />);

    expect(screen.getByTestId("compare-card-run-v1")).toHaveTextContent("72.0%");
    expect(screen.getByTestId("compare-card-run-v2")).toHaveTextContent("84.0%");
    expect(screen.getByTestId("compare-delta-summary")).toHaveTextContent("12.0 puan");
    expect(screen.queryByTestId("compare-mismatch-error")).not.toBeInTheDocument();
  });

  it("V2-T-F11.12-02: blocks delta comparison when full vs pilot or sampleSize differ", () => {
    const mismatched: ComparisonView = {
      baseline: {
        runId: "run-pilot",
        label: "Pilot",
        datasetName: "trsql_v2",
        sampleSize: 50,
        splitScope: "pilot",
        exRate: 0.8,
        exDenominator: 50,
        ciLow: 0.68,
        ciHigh: 0.89,
        p95LatencyMs: 350,
        gitSha: "11111111",
      },
      candidate: {
        runId: "run-full",
        label: "Full Eval",
        datasetName: "trsql_v2",
        sampleSize: 500,
        splitScope: "full",
        exRate: 0.76,
        exDenominator: 500,
        ciLow: 0.72,
        ciHigh: 0.8,
        p95LatencyMs: 520,
        gitSha: "22222222",
      },
    };

    render(<Compare view={mismatched} />);

    expect(screen.getByTestId("compare-mismatch-error")).toHaveTextContent(
      "Tam (full) ile pilot koşusu",
    );
    expect(screen.queryByTestId("compare-delta-summary")).not.toBeInTheDocument();
  });
});
