import { describe, expect, it } from "vitest";
import {
  UNKNOWN_METRIC_LABEL,
  buildReportCsv,
  formatMetricOrUnknown,
  formatNullableMetric,
  formatNullableText,
  formatTrCellValue,
  formatUtcToTrDateTime,
  neutralizeCsvText,
  trCasefold,
  trIncludes,
} from "./format";
import type { ResultReport } from "../types/contracts";

describe("utils/format", () => {
  describe("CSV formula injection neutralization", () => {
    it("neutralizes =, +, -, @, tab, CR triggers on string cells and headers", () => {
      expect(neutralizeCsvText("=CMD('calc')")).toBe("'=CMD('calc')");
      expect(neutralizeCsvText("+SUM(1,2)")).toBe("'+SUM(1,2)");
      expect(neutralizeCsvText("-1+1")).toBe("'-1+1");
      expect(neutralizeCsvText("@IMPORTXML('x')")).toBe("'@IMPORTXML('x')");
      expect(neutralizeCsvText("\t=1")).toBe("'\t=1");
      expect(neutralizeCsvText("\r=1")).toBe("'\r=1");
      expect(neutralizeCsvText("   =1+1")).toBe("'   =1+1");
      expect(neutralizeCsvText("\u000b=CMD('calc')")).toBe("'\u000b=CMD('calc')");
      expect(neutralizeCsvText("\u000c=1")).toBe("'\u000c=1");
      expect(neutralizeCsvText("\u00a0=1")).toBe("'\u00a0=1");
      expect(neutralizeCsvText("Normal Bayi")).toBe("Normal Bayi");
    });

    it("neutralizes malicious string cells/headers in buildReportCsv while preserving finite numbers", () => {
      const report: ResultReport = {
        title: "Güvenlik Testi",
        summary: "Özet",
        columns: ["=HEADER()", "bayi", "tutar"],
        rows: [
          ["=CMD('calc')", "+SUM(1,2)", -42.5],
          ["-1+1", "@HYPERLINK('x')", 0],
          ["\t=1+1", "  +2", null],
          ["\u000b=CMD('calc')", "\u000c=1", "\u00a0=1"],
        ],
        chart: { kind: "table", x: null, y: null },
        sql: "SELECT 1",
        metrics_used: [],
        truncated: false,
      };

      const csv = buildReportCsv(report);
      expect(csv.startsWith("\uFEFF")).toBe(true);
      const lines = csv.slice(1).split("\r\n");
      expect(lines[0]).toBe("'=HEADER();bayi;tutar");
      expect(lines[1]).toBe("'=CMD('calc');'+SUM(1,2);-42.5");
      expect(lines[2]).toBe("'-1+1;'@HYPERLINK('x');0");
      expect(lines[3]).toBe("'\t=1+1;'  +2;");
      expect(lines[4]).toBe("'\u000b=CMD('calc');'\u000c=1;'\u00a0=1");
    });
  });

  describe("Turkish locale casefold & search", () => {
    it("handles Turkish I/ı and İ/i deterministically without mutating original casing", () => {
      expect(trCasefold("İSTANBUL")).toBe("istanbul");
      expect(trCasefold("IĞDIR")).toBe("ığdır");
      expect(trCasefold("I\u0307STANBUL")).toBe("istanbul");

      expect(trIncludes("İstanbul Bölgesi", "istanbul")).toBe(true);
      expect(trIncludes("Iğdır Bayisi", "ığdır")).toBe(true);
      expect(trIncludes("ığdır", "IĞDIR")).toBe(true);
      expect(trIncludes("istanbul", "İSTANBUL")).toBe(true);
      expect(trIncludes("İstanbul", "ankara")).toBe(false);
      expect(trIncludes("İstanbul", "   ")).toBe(true);
    });
  });

  describe("Null-safe metric formatting", () => {
    it("renders null/undefined/NaN/Infinity as 'Ölçüm yok' and preserves measured 0", () => {
      expect(UNKNOWN_METRIC_LABEL).toBe("Ölçüm yok");
      expect(formatNullableMetric(null)).toBe("Ölçüm yok");
      expect(formatNullableMetric(undefined)).toBe("Ölçüm yok");
      expect(formatNullableMetric(Number.NaN)).toBe("Ölçüm yok");
      expect(formatNullableMetric(Number.POSITIVE_INFINITY)).toBe("Ölçüm yok");
      expect(formatMetricOrUnknown(null)).toBe("Ölçüm yok");

      expect(formatNullableMetric(0)).toBe("0");
      expect(formatNullableMetric(-0)).toBe("0");
      expect(formatNullableMetric(-0, { decimals: 1, suffix: "%" })).toBe("0,0%");
      expect(formatNullableMetric(0, { multiplier: -1 })).toBe("0");
      expect(formatNullableMetric(0, { decimals: 1, suffix: "%" })).toBe("0,0%");
      expect(formatNullableMetric(0.75, { decimals: 1, multiplier: 100, suffix: "%" })).toBe("75,0%");
      expect(formatNullableMetric(125000.75)).toBe("125.000,75");
      expect(formatNullableMetric(5120, { suffix: "MiB" })).toBe("5.120 MiB");
    });

    it("keeps formatTrCellValue(null) as em-dash and handles booleans/numbers", () => {
      expect(formatTrCellValue(null)).toBe("—");
      expect(formatTrCellValue(true)).toBe("Evet");
      expect(formatTrCellValue(false)).toBe("Hayır");
      expect(formatTrCellValue(150000)).toBe("150.000");
      expect(formatTrCellValue(-0)).toBe("0");
    });

    it("formats UTC ISO timestamps safely and falls back to 'Ölçüm yok' on invalid dates", () => {
      expect(formatUtcToTrDateTime(null)).toBe("Ölçüm yok");
      expect(formatUtcToTrDateTime("not-a-date")).toBe("Ölçüm yok");
      const formatted = formatUtcToTrDateTime("2026-12-01T10:00:00Z");
      expect(formatted).not.toContain("Invalid Date");
      expect(formatted).not.toBe("Ölçüm yok");
    });

    it("formats nullable text cleanly", () => {
      expect(formatNullableText(null)).toBe("Ölçüm yok");
      expect(formatNullableText("   ")).toBe("Ölçüm yok");
      expect(formatNullableText("qwen2.5-coder-7b-q4")).toBe("qwen2.5-coder-7b-q4");
    });
  });
});
