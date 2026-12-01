import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { SchemaExplorer } from "./SchemaExplorer";
import type { SchemaView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("SchemaExplorer (V2/F11.05)", () => {
  const initialView: SchemaView = {
    connectionId: "conn-erp",
    schemaHash: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    scopeHash: "1111111111111111111111111111111111111111111111111111111111111111",
    snapshotRevision: "snap-v1",
    isSyntheticFixture: true,
    entries: [
      {
        qualifiedTable: "sales.orders",
        columnName: "amount",
        dataType: "DECIMAL(12,2)",
        nullable: false,
        isPrimaryKey: false,
        canonicalTerms: ["Satış Tutarı"],
        description: "İndirim sonrası net sipariş tutarı",
      },
      {
        qualifiedTable: "hr.employees",
        columnName: "bonus",
        dataType: "DECIMAL(10,2)",
        nullable: true,
        isPrimaryKey: false,
        canonicalTerms: ["Prim"],
        description: "Yıllık performans primi",
      },
    ],
  };

  it("V2-T-F11.05-01: displays column types, glossary descriptions, and filters by search", () => {
    render(<SchemaExplorer view={initialView} />);

    expect(screen.getByTestId("explorer-row-sales.orders.amount")).toHaveTextContent("DECIMAL(12,2)");
    expect(screen.getByTestId("explorer-desc-sales.orders.amount")).toHaveTextContent(
      "İndirim sonrası net sipariş tutarı",
    );

    fireEvent.click(screen.getByText(/sales\.orders\.amount/));
    expect(screen.getByTestId("schema-explorer-detail")).toHaveTextContent("Satış Tutarı");

    fireEvent.change(screen.getByTestId("schema-search-input"), { target: { value: "Satış" } });
    expect(screen.getByTestId("explorer-row-sales.orders.amount")).toBeInTheDocument();
    expect(screen.queryByTestId("explorer-row-hr.employees.bonus")).not.toBeInTheDocument();
  });

  it("V2-T-F11.05-02: clears stale search/detail cache when scopeHash changes", () => {
    const { rerender } = render(<SchemaExplorer view={initialView} />);

    fireEvent.change(screen.getByTestId("schema-search-input"), { target: { value: "bonus" } });
    fireEvent.click(screen.getByText(/hr\.employees\.bonus/));
    expect(screen.getByTestId("schema-explorer-detail")).toBeInTheDocument();

    const updatedScopeView: SchemaView = {
      connectionId: "conn-erp",
      schemaHash: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      scopeHash: "2222222222222222222222222222222222222222222222222222222222222222",
      snapshotRevision: "snap-v2",
      entries: [initialView.entries[0]],
    };

    rerender(<SchemaExplorer view={updatedScopeView} />);

    expect((screen.getByTestId("schema-search-input") as HTMLInputElement).value).toBe("");
    expect(screen.queryByTestId("schema-explorer-detail")).not.toBeInTheDocument();
    expect(screen.queryByTestId("explorer-row-hr.employees.bonus")).not.toBeInTheDocument();
    expect(screen.getByTestId("schema-explorer-revision")).toHaveTextContent("snap-v2");
  });
});
