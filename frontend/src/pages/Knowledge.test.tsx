import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Knowledge } from "./Knowledge";
import type { KnowledgeView } from "../types/contracts";

afterEach(() => {
  cleanup();
});

describe("Knowledge UI (V2/F11.07)", () => {
  it("V2-T-F11.07-01: displays approved documents and allows separate reviewer approval", () => {
    const onApprove = vi.fn();
    const view: KnowledgeView = {
      currentUserId: "approver-2",
      canApprove: true,
      isSyntheticFixture: true,
      documents: [
        {
          docId: "doc-approved",
          title: "Net Ciro Rehberi",
          source: "finance_glossary",
          status: "approved",
          version: 2,
          contentHash: "abcdef1234567890",
          authorId: "author-1",
          summary: "İade düşülmüş sipariş tutarıdır.",
          containsRawPii: false,
        },
        {
          docId: "doc-review",
          title: "Vergi Yılı Notu",
          source: "legal_policy",
          status: "review",
          version: 1,
          contentHash: "9876543210abcdef",
          authorId: "author-1",
          summary: "Mali yıl Nisan ayında başlar.",
          containsRawPii: false,
        },
      ],
    };

    render(<Knowledge view={view} onApproveDoc={onApprove} />);

    expect(screen.getByTestId("kb-doc-doc-approved")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("approve-doc-doc-review"));
    expect(onApprove).toHaveBeenCalledWith("doc-review");

    fireEvent.change(screen.getByTestId("kb-status-filter"), { target: { value: "approved" } });
    expect(screen.getByTestId("kb-doc-doc-approved")).toBeInTheDocument();
    expect(screen.queryByTestId("kb-doc-doc-review")).not.toBeInTheDocument();
  });

  it("V2-T-F11.07-02: suppresses raw PII docs and prevents unauthorized or self approval", () => {
    const onApprove = vi.fn();
    const view: KnowledgeView = {
      currentUserId: "author-1",
      canApprove: true,
      documents: [
        {
          docId: "doc-self",
          title: "Kendi Taslağım",
          source: "draft",
          status: "review",
          version: 1,
          contentHash: "1111111111",
          authorId: "author-1",
          summary: "Görev ayrılığı gereği kendi kendine onaylanamaz.",
          containsRawPii: false,
        },
        {
          docId: "doc-pii",
          title: "Ham TCKN Dökümü",
          source: "raw_dump",
          status: "approved",
          version: 1,
          contentHash: "2222222222",
          authorId: "other-user",
          summary: "TCKN 11111111111",
          containsRawPii: true,
        },
      ],
    };

    render(<Knowledge view={view} onApproveDoc={onApprove} />);

    expect(screen.queryByTestId("kb-doc-doc-pii")).not.toBeInTheDocument();
    expect(screen.getByTestId("approve-doc-doc-self")).toBeDisabled();
    expect(onApprove).not.toHaveBeenCalled();
  });
});
