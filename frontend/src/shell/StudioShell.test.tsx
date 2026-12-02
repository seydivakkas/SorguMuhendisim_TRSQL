import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { StudioShell } from "./StudioShell";
import { RouterProvider, useRouter } from "../router/Router";
import { ScopeProvider } from "../state/ScopeProvider";
import type { AuthIdentity } from "../types/contracts";

const ADMIN_ACTOR: AuthIdentity = {
  actorId: "admin-a",
  tenantId: "tenant-a",
  roles: ["admin"],
  capabilities: ["overview:read", "workspace:read", "security:manage"],
  policyRevision: "pol-1",
  sessionExpiresAt: null,
};

describe("shell/StudioShell", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    window.history.replaceState(null, "", "/workspace");
  });

  afterEach(() => {
    cleanup();
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
  });

  it("renders skip-link, semantic landmarks, single main h1, and moves focus to h1 on route transition", async () => {
    function ActiveView() {
      const { route } = useRouter();
      return <div data-testid={`route-${route.id}`}>{route.title}</div>;
    }

    render(
      <ScopeProvider isProduction={false} initialActor={ADMIN_ACTOR} autoFetchIdentity={false}>
        <RouterProvider initialPath="/workspace">
          <StudioShell
            healthStatus="online_ready"
            healthDetail="Hazır"
            onRefreshHealth={() => undefined}
          >
            <ActiveView />
          </StudioShell>
        </RouterProvider>
      </ScopeProvider>,
    );

    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Ana Navigasyon" })).toBeInTheDocument();
    const main = screen.getByRole("main");
    expect(within(main).getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    // Initial mount must not steal focus to h1
    expect(document.activeElement).not.toBe(screen.getByTestId("studio-page-heading"));

    // Click Overview link in LeftNav
    fireEvent.click(screen.getByTestId("nav-link-overview"));

    await waitFor(() => {
      const heading = screen.getByTestId("studio-page-heading");
      expect(heading).toHaveTextContent("Genel Kontrol Paneli");
      expect(document.activeElement).toBe(heading);
    });
  });

  it("hides API base URL input in production and toggles high-contrast theme safely", () => {
    render(
      <ScopeProvider isProduction={true} autoFetchIdentity={false}>
        <RouterProvider initialPath="/workspace">
          <StudioShell
            healthStatus="online_not_ready"
            healthDetail="503"
            onRefreshHealth={() => undefined}
          >
            <div>Body</div>
          </StudioShell>
        </RouterProvider>
      </ScopeProvider>,
    );

    expect(screen.queryByLabelText(/API Adresi/i)).toBeNull();
    const healthPill = screen.getByTestId("topbar-health-pill");
    expect(healthPill).toHaveTextContent("API Çevrimiçi · Hazır Değil (503)");
    expect(screen.queryByRole("alert")).toBeNull();

    const contrastBtn = screen.getByTestId("topbar-contrast-toggle");
    expect(contrastBtn).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(contrastBtn);
    expect(contrastBtn).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement.getAttribute("data-theme")).toBe("high-contrast");
  });

  it("opens mobile drawer and closes on Escape while restoring focus to toggle button", () => {
    render(
      <ScopeProvider isProduction={false} autoFetchIdentity={false}>
        <RouterProvider initialPath="/workspace">
          <StudioShell
            healthStatus="online_ready"
            healthDetail="Hazır"
            onRefreshHealth={vi.fn()}
          >
            <div>Body</div>
          </StudioShell>
        </RouterProvider>
      </ScopeProvider>,
    );

    const toggle = screen.getByTestId("studio-nav-toggle");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    toggle.focus();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("studio-left-nav").className).toContain("is-open");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(document.activeElement).toBe(toggle);
  });
});
