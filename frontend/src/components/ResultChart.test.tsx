import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { ResultChart } from "./ResultChart";
import type { ResultReport } from "../types/contracts";

afterEach(cleanup);

const report: ResultReport = {
  title: "Nisan cirosu",
  summary: "PostgreSQL NUMERIC sonucu",
  columns: ["customer_name", "ciro"],
  rows: [["Müşteri 04", "21000.00"], ["Müşteri 01", "17500.00"], ["Müşteri 03", "17100.00"]],
  chart: { kind: "bar", x: "customer_name", y: "ciro" },
  sql: "SELECT customer_name, ciro FROM sales_report",
  metrics_used: [],
  truncated: false,
};

describe("Fixed Core: PostgreSQL decimal chart wire contract", () => {
  it("draws exact decimal string labels without mutating source rows", () => {
    const { container } = render(<ResultChart report={report} />);
    expect(screen.getByRole("img", { name: "Nisan cirosu grafiği" })).toBeVisible();
    expect(Array.from(container.querySelectorAll("rect title")).map((el) => el.textContent))
      .toEqual(["Müşteri 04: 21.000,00", "Müşteri 01: 17.500,00", "Müşteri 03: 17.100,00"]);
    expect(report.rows[0][1]).toBe("21000.00");
  });
  it("does not coerce null, currency text or unknown axes", () => {
    const { rerender } = render(<ResultChart report={{ ...report, rows: [["A", null]] }} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    rerender(<ResultChart report={{ ...report, rows: [["A", "12 TL"]] }} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    rerender(<ResultChart report={{ ...report, chart: { ...report.chart, y: "missing" } }} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
  it("preserves high precision labels while using numeric geometry", () => {
    const { container } = render(<ResultChart report={{ ...report, rows: [["A", "1234.123456789"]] }} />);
    expect(container.querySelector("rect title")?.textContent).toBe("A: 1.234,123456789");
  });
});
