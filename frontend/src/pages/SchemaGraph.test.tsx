import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { SchemaGraph } from "./SchemaGraph";
import type { SchemaGraphView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("SchemaGraph ER diagram (V2/F11.04)", () => {
  it("V2-T-F11.04-01: renders composite FK columns and cardinality cleanly", () => {
    const view: SchemaGraphView = {
      connectionId: "conn-erp",
      scopeHash: "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
      isSyntheticFixture: true,
      nodes: [
        {
          qualifiedName: "erp.tenants",
          tableName: "tenants",
          schemaName: "erp",
          columns: [
            { name: "org_id", dataType: "INTEGER", isPrimaryKey: true },
            { name: "branch_id", dataType: "INTEGER", isPrimaryKey: true },
          ],
        },
        {
          qualifiedName: "erp.orders",
          tableName: "orders",
          schemaName: "erp",
          columns: [
            { name: "id", dataType: "INTEGER", isPrimaryKey: true },
            { name: "org_id", dataType: "INTEGER", isPrimaryKey: false },
            { name: "branch_id", dataType: "INTEGER", isPrimaryKey: false },
          ],
        },
      ],
      edges: [
        {
          constraintName: "fk_orders_tenant_composite",
          fromTable: "erp.orders",
          fromColumns: ["org_id", "branch_id"],
          toTable: "erp.tenants",
          toColumns: ["org_id", "branch_id"],
          cardinality: "N:1",
        },
      ],
    };

    render(<SchemaGraph graph={view} />);

    expect(screen.getByTestId("graph-node-erp.tenants")).toBeInTheDocument();
    expect(screen.getByTestId("graph-node-erp.orders")).toBeInTheDocument();
    expect(screen.getByTestId("graph-edge-fk_orders_tenant_composite")).toHaveTextContent(
      "erp.orders (org_id, branch_id) → erp.tenants (org_id, branch_id)",
    );
    expect(screen.getByTestId("edge-cardinality-fk_orders_tenant_composite")).toHaveTextContent(
      "[N:1]",
    );
  });

  it("V2-T-F11.04-02: hides denied nodes and dangling FK edges pointing to denied tables", () => {
    const view: SchemaGraphView = {
      connectionId: "conn-erp",
      scopeHash: "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
      deniedTables: ["hr.salaries"],
      nodes: [
        {
          qualifiedName: "sales.orders",
          tableName: "orders",
          columns: [{ name: "id", dataType: "INTEGER", isPrimaryKey: true }],
        },
        {
          qualifiedName: "hr.salaries",
          tableName: "salaries",
          columns: [{ name: "emp_id", dataType: "INTEGER", isPrimaryKey: true }],
        },
      ],
      edges: [
        {
          constraintName: "fk_orders_secret_salary",
          fromTable: "sales.orders",
          fromColumns: ["id"],
          toTable: "hr.salaries",
          toColumns: ["emp_id"],
          cardinality: "unknown",
        },
      ],
    };

    render(<SchemaGraph graph={view} />);

    expect(screen.getByTestId("graph-node-sales.orders")).toBeInTheDocument();
    expect(screen.queryByTestId("graph-node-hr.salaries")).not.toBeInTheDocument();
    expect(screen.queryByTestId("graph-edge-fk_orders_secret_salary")).not.toBeInTheDocument();
  });
});
