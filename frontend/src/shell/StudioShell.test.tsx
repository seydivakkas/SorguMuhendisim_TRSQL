import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { StudioShell } from "./StudioShell";
import { matchRoute, STUDIO_ROUTES } from "./routes";

// UI-S01 (V2-T-F11.16-01/02): every menu route, direct URL, back/forward, unknown path.
// UI-S39: pages without a live backend get no callbacks and no data (no fake success).

function visit(path: string) {
  window.history.replaceState(null, "", path);
}

describe("StudioShell", () => {
  let fetchSpy: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchSpy = vi.fn(async () => ({
      ok: true,
      status: 200,
      statusText: "OK",
      json: async () => ({ status: "ok" }),
    }));
    vi.stubGlobal("fetch", fetchSpy);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    visit("/");
  });

  it("lists all 16 F11 pages exactly once in navigation", () => {
    visit("/overview");
    render(<StudioShell />);
    const nav = screen.getByRole("navigation", { name: "Studio gezinme" });
    const links = within(nav).getAllByRole("link");
    expect(links).toHaveLength(16);
    expect(new Set(STUDIO_ROUTES.map((r) => r.taskId)).size).toBe(16);
    expect(new Set(STUDIO_ROUTES.map((r) => r.path)).size).toBe(16);
  });

  it.each(STUDIO_ROUTES.filter((r) => r.key !== "workspace").map((r) => [r.path, r.title]))(
    "renders %s on direct URL with its availability notice and no network call",
    (path, title) => {
      visit(path);
      render(<StudioShell />);
      expect(screen.getByRole("heading", { level: 1, name: title })).toBeInTheDocument();
      expect(screen.getByTestId("route-availability")).toBeInTheDocument();
      expect(fetchSpy).not.toHaveBeenCalled();
    },
  );

  it("redirects root to the live workspace and keeps the v1 flow", () => {
    visit("/");
    render(<StudioShell />);
    expect(screen.getByRole("heading", { level: 1, name: "Türkçe Sorgu" })).toBeInTheDocument();
    expect(screen.queryByTestId("route-availability")).not.toBeInTheDocument();
    expect(matchRoute("/")?.key).toBe("workspace");
  });

  it("shows a 404 page for unknown paths", () => {
    visit("/yok-boyle-sayfa");
    render(<StudioShell />);
    expect(screen.getByTestId("route-not-found")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Türkçe Sorgu sayfasına dön" }));
    expect(window.location.pathname).toBe("/workspace");
  });

  it("navigates via links and supports back/forward", () => {
    visit("/overview");
    render(<StudioShell />);
    fireEvent.click(screen.getByRole("link", { name: /Denetim/ }));
    expect(window.location.pathname).toBe("/audit");
    expect(screen.getByRole("heading", { level: 1, name: "Denetim" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Denetim/ })).toHaveAttribute("aria-current", "page");

    act(() => {
      window.history.replaceState(null, "", "/overview");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(screen.getByRole("heading", { level: 1, name: "Genel Bakış" })).toBeInTheDocument();
  });

  it("moves focus to the page heading after navigation", () => {
    visit("/overview");
    render(<StudioShell />);
    fireEvent.click(screen.getByRole("link", { name: /Ayarlar/ }));
    expect(screen.getByRole("heading", { level: 1, name: "Ayarlar" })).toHaveFocus();
  });

  it("normalizes trailing slashes", () => {
    expect(matchRoute("/schema/graph/")?.key).toBe("schema-graph");
    expect(matchRoute("/schema")).toBeNull();
  });
});
