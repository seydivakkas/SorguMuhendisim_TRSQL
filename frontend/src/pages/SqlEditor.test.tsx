import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { SqlEditor } from "./SqlEditor";
import type { SqlEditorState } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("SqlEditor UI (V2/F11.06)", () => {
  it("V2-T-F11.06-01: authorized edit invalidates prior approval and submits candidate to L6", () => {
    const onSubmitApproval = vi.fn();
    const state: SqlEditorState = {
      originalSql: 'SELECT COUNT(*) FROM "orders"',
      currentSql: 'SELECT COUNT(*) FROM "orders"',
      readOnly: false,
      canEditSql: true,
      hasValidApprovalToken: true,
      explainPlanText: "Seq Scan on orders (cost=0.00..12.00 rows=50 width=8)",
      isSyntheticFixture: true,
    };

    render(<SqlEditor state={state} onSubmitForApproval={onSubmitApproval} />);

    const textarea = screen.getByTestId("sql-editor-textarea");
    fireEvent.change(textarea, {
      target: { value: 'SELECT SUM(amount) FROM "orders"' },
    });

    expect(screen.getByTestId("sql-editor-reapproval-warning")).toHaveTextContent("yeni onay");
    fireEvent.click(screen.getByTestId("sql-editor-submit-approval-btn"));
    expect(onSubmitApproval).toHaveBeenCalledWith('SELECT SUM(amount) FROM "orders"');
  });

  it("V2-T-F11.06-02: defaults to read-only and has no direct raw SQL execution control", () => {
    const onSubmitApproval = vi.fn();
    const state: SqlEditorState = {
      originalSql: 'SELECT COUNT(*) FROM "orders"',
      currentSql: 'SELECT COUNT(*) FROM "orders"',
      readOnly: true,
      canEditSql: false,
      hasValidApprovalToken: true,
      explainPlanText: null,
    };

    render(<SqlEditor state={state} onSubmitForApproval={onSubmitApproval} />);

    expect(screen.getByTestId("sql-editor-textarea")).toHaveAttribute("readonly");
    expect(screen.getByTestId("sql-editor-submit-approval-btn")).toBeDisabled();
    expect(screen.queryByRole("button", { name: /Çalıştır|Yürüt|Execute/i })).toBeNull();
  });
});
