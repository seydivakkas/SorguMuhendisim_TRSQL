import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Connections } from "./Connections";
import type { ConnectionView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Connections UI (V2/F11.03)", () => {
  it("V2-T-F11.03-01: lists authorized connections and clears write-only secret input after submit", () => {
    const onSelect = vi.fn();
    const onCreate = vi.fn();
    const view: ConnectionView = {
      activeConnectionId: "conn-erp",
      canManageConnections: true,
      isSyntheticFixture: true,
      connections: [
        {
          connectionId: "conn-erp",
          dialect: "postgres",
          allowedSchemas: ["sales", "public"],
          revision: 2,
          enabled: true,
          ready: true,
        },
        {
          connectionId: "conn-crm",
          dialect: "postgres",
          allowedSchemas: ["crm"],
          revision: 1,
          enabled: true,
          ready: null,
        },
      ],
    };

    render(<Connections view={view} onSelectConnection={onSelect} onSubmitCreate={onCreate} />);

    expect(screen.getByTestId("conn-item-conn-erp")).toBeInTheDocument();
    expect(screen.getByTestId("conn-item-conn-crm")).toHaveTextContent("Ölçüm yok");
    fireEvent.click(screen.getByTestId("select-conn-conn-crm"));
    expect(onSelect).toHaveBeenCalledWith("conn-crm");

    const secretInput = screen.getByTestId("conn-secret-input") as HTMLInputElement;
    expect(secretInput.type).toBe("password");
    fireEvent.change(screen.getByTestId("conn-id-input"), { target: { value: "conn-hr" } });
    fireEvent.change(secretInput, { target: { value: "vault:hr_ro" } });
    fireEvent.submit(screen.getByTestId("connection-create-form"));

    expect(onCreate).toHaveBeenCalledWith({
      connectionId: "conn-hr",
      dialect: "postgres",
      secretRef: "vault:hr_ro",
    });
    expect(secretInput.value).toBe("");
  });

  it("V2-T-F11.03-02: never exposes DSN strings and blocks selecting unknown connection IDs", () => {
    const onSelect = vi.fn();
    const view: ConnectionView = {
      activeConnectionId: "conn-erp",
      canManageConnections: false,
      connections: [
        {
          connectionId: "conn-erp",
          dialect: "postgres",
          allowedSchemas: ["sales"],
          revision: 1,
          enabled: true,
          ready: true,
        },
      ],
    };

    const { container } = render(<Connections view={view} onSelectConnection={onSelect} />);
    expect(container.textContent).not.toMatch(/postgresql:\/\//i);
    expect(container.textContent).not.toMatch(/password=/i);

    fireEvent.click(screen.getByTestId("try-unknown-conn"));
    expect(screen.getByTestId("connection-selection-error")).toHaveTextContent("unknown-db-999");
    expect(onSelect).not.toHaveBeenCalled();
  });
});
