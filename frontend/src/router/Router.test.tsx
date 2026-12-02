import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { RouteGuard } from "./RouteGuard";
import { RouterProvider, useRouter } from "./Router";
import { NAV_GROUPS, STUDIO_ROUTES, hasRouteAccess, matchRoute } from "./routes";
import { ScopeProvider } from "../state/ScopeProvider";
import type { AuthIdentity } from "../types/contracts";

const ADMIN_ACTOR: AuthIdentity = {
  actorId: "admin-a",
  tenantId: "tenant-a",
  roles: ["admin"],
  capabilities: [
    "overview:read",
    "workspace:read",
    "sql:explain",
    "history:read",
    "connections:manage",
    "schema:read",
    "knowledge:read",
    "metrics_catalog:read",
    "dashboard:read",
    "benchmarks:read",
    "compare:read",
    "runtime:read",
    "security:manage",
    "audit:read_global",
    "release:manage",
  ],
  policyRevision: "pol-1",
  sessionExpiresAt: null,
};

const ANALYST_ACTOR: AuthIdentity = {
  actorId: "analyst-a",
  tenantId: "tenant-a",
  roles: ["analyst"],
  capabilities: [
    "overview:read",
    "workspace:read",
    "sql:explain",
    "history:read",
    "schema:read",
    "knowledge:read",
    "metrics_catalog:read",
    "dashboard:read",
    "benchmarks:read",
    "compare:read",
    "audit:read_scoped",
  ],
  policyRevision: "pol-1",
  sessionExpiresAt: null,
};

describe("router/Router & RouteGuard", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
  });

  afterEach(() => {
    cleanup();
    window.history.replaceState(null, "", "/");
  });

  it("defines all 16 F11 routes across the 6 Turkish navigation groups", () => {
    expect(STUDIO_ROUTES).toHaveLength(16);
    expect(NAV_GROUPS.map((g) => g.label)).toEqual([
      "Genel",
      "Sorgulama",
      "Veri & Semantik",
      "Analitik",
      "Araştırma",
      "Yönetim",
    ]);
    for (const route of STUDIO_ROUTES) {
      expect(hasRouteAccess(route, "authenticated", ADMIN_ACTOR.capabilities)).toBe(true);
    }
    const securityRoute = STUDIO_ROUTES.find((r) => r.path === "/security")!;
    expect(hasRouteAccess(securityRoute, "authenticated", ANALYST_ACTOR.capabilities)).toBe(false);
    expect(hasRouteAccess(securityRoute, "anonymous", ADMIN_ACTOR.capabilities)).toBe(false);
  });

  it("redirects / to /workspace via replaceState and normalizes trailing slashes", () => {
    function RouteProbe() {
      const { pathname, route } = useRouter();
      return (
        <div>
          <span data-testid="path">{pathname}</span>
          <span data-testid="id">{route.id}</span>
        </div>
      );
    }

    render(
      <RouterProvider>
        <RouteProbe />
      </RouterProvider>,
    );

    expect(window.location.pathname).toBe("/workspace");
    expect(screen.getByTestId("path")).toHaveTextContent("/workspace");
    expect(screen.getByTestId("id")).toHaveTextContent("workspace");

    expect(matchRoute("/connections/").route.id).toBe("connections");
    expect(matchRoute("/bilinmeyen-rota").isNotFound).toBe(true);
  });

  it("renders 404 NotFoundView for unknown URLs and navigates back to /workspace", () => {
    function ProtectedPage() {
      return <div data-testid="child-ok">OK</div>;
    }

    render(
      <ScopeProvider autoFetchIdentity={false}>
        <RouterProvider initialPath="/olmayan-sayfa">
          <RouteGuard>
            <ProtectedPage />
          </RouteGuard>
        </RouterProvider>
      </ScopeProvider>,
    );

    expect(screen.getByTestId("status-not-found")).toBeInTheDocument();
    expect(screen.queryByTestId("child-ok")).not.toBeInTheDocument();

    const homeLink = screen.getByRole("link", { name: /Çalışma Alanına Dön/i });
    fireEvent.click(homeLink);
    expect(window.location.pathname).toBe("/workspace");
  });

  it("blocks unauthorized deep-link in RouteGuard with 403 and zero child mount / fetches", () => {
    const privilegedFetchSpy = vi.fn();
    function PrivilegedSecurityChild() {
      privilegedFetchSpy();
      return <div data-testid="privileged-content">Secret Policy</div>;
    }

    render(
      <ScopeProvider initialActor={ANALYST_ACTOR} autoFetchIdentity={false}>
        <RouterProvider initialPath="/security">
          <RouteGuard>
            <PrivilegedSecurityChild />
          </RouteGuard>
        </RouterProvider>
      </ScopeProvider>,
    );

    expect(screen.getByTestId("status-forbidden")).toBeInTheDocument();
    expect(screen.queryByTestId("privileged-content")).not.toBeInTheDocument();
    expect(privilegedFetchSpy).not.toHaveBeenCalled();
  });

  it("updates route on browser popstate back/forward events", () => {
    function RouteProbe() {
      const { pathname, navigate } = useRouter();
      return (
        <div>
          <span data-testid="path">{pathname}</span>
          <button type="button" onClick={() => navigate("/overview")}>
            GoOverview
          </button>
        </div>
      );
    }

    render(
      <RouterProvider>
        <RouteProbe />
      </RouterProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "GoOverview" }));
    expect(screen.getByTestId("path")).toHaveTextContent("/overview");

    act(() => {
      window.history.pushState({}, "", "/connections");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(screen.getByTestId("path")).toHaveTextContent("/connections");
  });
});
