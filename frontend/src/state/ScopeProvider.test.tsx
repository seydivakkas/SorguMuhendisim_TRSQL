import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { useEffect, useState } from "react";
import { TrsqlApiError } from "../api/client";
import {
  ScopeProvider,
  useScope,
  useScopedResource,
  validateDevApiBaseUrl,
} from "./ScopeProvider";

function jsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? "OK" : "Error",
    json: async () => payload,
  } as Response;
}

describe("state/ScopeProvider", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.documentElement.removeAttribute("data-theme");
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it("locks apiBaseUrl to /api in production and validates dev loopback URLs", () => {
    expect(validateDevApiBaseUrl("/api")).toBe("/api");
    expect(validateDevApiBaseUrl("http://127.0.0.1:8000")).toBe("http://127.0.0.1:8000");
    expect(validateDevApiBaseUrl("http://localhost:8000/api/")).toBe("http://localhost:8000/api");
    expect(validateDevApiBaseUrl("https://evil.example.com/api")).toBeNull();
    expect(validateDevApiBaseUrl("//evil.example.com")).toBeNull();
    expect(validateDevApiBaseUrl("/\\evil.com")).toBeNull();
    expect(validateDevApiBaseUrl("/\\evil.com/api")).toBeNull();
    expect(validateDevApiBaseUrl("/\t/evil.com")).toBeNull();
    expect(validateDevApiBaseUrl("javascript:alert(1)")).toBeNull();
    expect(validateDevApiBaseUrl("http://user:pass@localhost:8000")).toBeNull();

    let scopeApi: ReturnType<typeof useScope> | null = null;
    function Probe() {
      scopeApi = useScope();
      return <div data-testid="base">{scopeApi.apiBaseUrl}</div>;
    }

    render(
      <ScopeProvider isProduction={true} initialApiBaseUrl="http://127.0.0.1:8000">
        <Probe />
      </ScopeProvider>,
    );

    expect(screen.getByTestId("base")).toHaveTextContent("/api");
    act(() => {
      const ok = scopeApi!.setApiBaseUrl("http://127.0.0.1:8000");
      expect(ok).toBe(false);
    });
    expect(screen.getByTestId("base")).toHaveTextContent("/api");
  });

  it("keeps bearer token memory-only while persisting only highContrast preference", async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse({
        actor_id: "analyst-a",
        tenant_id: "tenant-a",
        roles: ["analyst"],
        capabilities: ["schema:read"],
        policy_revision: "pol-1",
        session_expires_at: null,
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    let scopeApi: ReturnType<typeof useScope> | null = null;
    function Probe() {
      scopeApi = useScope();
      return <div data-testid="actor">{scopeApi.actor?.actorId ?? "anon"}</div>;
    }

    render(
      <ScopeProvider>
        <Probe />
      </ScopeProvider>,
    );

    // Empty token must NOT trigger /v2/auth/me
    expect(fetchMock).not.toHaveBeenCalled();

    act(() => {
      scopeApi!.setToken("secret-tok-999");
      scopeApi!.setHighContrast(true);
    });

    await waitFor(() => {
      expect(screen.getByTestId("actor")).toHaveTextContent("analyst-a");
    });
    expect(document.documentElement.getAttribute("data-theme")).toBe("high-contrast");
    expect(window.localStorage.getItem("trsql.ui.highContrast")).toBe("true");
    expect(JSON.stringify(window.localStorage)).not.toContain("secret-tok-999");
    expect(JSON.stringify(window.sessionStorage)).not.toContain("secret-tok-999");
  });

  it("aborts in-flight scoped requests, discards stale responses, and fires onScopePurge on connection switch", async () => {
    let capturedSignalA: AbortSignal | null = null;
    let resolveA!: (value: string) => void;
    let callCount = 0;

    function ScopedConsumer() {
      const { connectionId, setConnectionId, contextEpoch, onScopePurge } = useScope();
      const [purgedCount, setPurgedCount] = useState(0);

      useEffect(() => {
        return onScopePurge(() => setPurgedCount((c) => c + 1));
      }, [onScopePurge]);

      const { state } = useScopedResource<string>(
        "test-schema",
        (signal) => {
          callCount += 1;
          if (callCount === 1) {
            capturedSignalA = signal;
            return new Promise<string>((resolve) => {
              resolveA = resolve;
            });
          }
          return Promise.resolve(`data-${connectionId}`);
        },
        { deps: [connectionId] },
      );

      return (
        <div>
          <span data-testid="epoch">{contextEpoch}</span>
          <span data-testid="purged">{purgedCount}</span>
          <span data-testid="status">{state.status}</span>
          <span data-testid="data">
            {state.status === "ready" ? state.data : "none"}
          </span>
          <button
            type="button"
            onClick={() => setConnectionId("conn-b")}
          >
            Switch
          </button>
        </div>
      );
    }

    render(
      <ScopeProvider initialConnectionId="conn-a">
        <ScopedConsumer />
      </ScopeProvider>,
    );

    await waitFor(() => expect(capturedSignalA).not.toBeNull());
    expect(capturedSignalA!.aborted).toBe(false);

    act(() => {
      screen.getByRole("button", { name: "Switch" }).click();
    });

    await waitFor(() => {
      expect(screen.getByTestId("data")).toHaveTextContent("data-conn-b");
    });
    expect(capturedSignalA!.aborted).toBe(true);
    expect(Number(screen.getByTestId("purged").textContent)).toBeGreaterThanOrEqual(1);

    // Late resolution from conn-a must be discarded
    act(() => {
      resolveA("STALE_A");
    });
    expect(screen.getByTestId("data")).toHaveTextContent("data-conn-b");
  });

  it("purges auth when /v2/auth/me or a scoped resource returns HTTP 401", async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse({ detail: "Token süresi doldu" }, 401),
    );
    vi.stubGlobal("fetch", fetchMock);

    let scopeApi: ReturnType<typeof useScope> | null = null;
    function Probe() {
      scopeApi = useScope();
      return (
        <div>
          <span data-testid="tok">{scopeApi.token || "empty"}</span>
          <span data-testid="auth-status">{scopeApi.authStatus}</span>
        </div>
      );
    }

    render(
      <ScopeProvider>
        <Probe />
      </ScopeProvider>,
    );

    act(() => {
      scopeApi!.setToken("expired-tok");
    });

    await waitFor(() => {
      expect(screen.getByTestId("tok")).toHaveTextContent("empty");
      expect(screen.getByTestId("auth-status")).toHaveTextContent("anonymous");
    });
  });

  it("clears token and bumps epoch when dev apiBaseUrl changes origin", () => {
    let scopeApi: ReturnType<typeof useScope> | null = null;
    function Probe() {
      scopeApi = useScope();
      return (
        <div>
          <span data-testid="tok">{scopeApi.token || "empty"}</span>
          <span data-testid="epoch">{scopeApi.contextEpoch}</span>
        </div>
      );
    }

    render(
      <ScopeProvider
        isProduction={false}
        initialToken="tok-origin-a"
        autoFetchIdentity={false}
      >
        <Probe />
      </ScopeProvider>,
    );

    const initialEpoch = Number(screen.getByTestId("epoch").textContent);
    expect(screen.getByTestId("tok")).toHaveTextContent("tok-origin-a");

    act(() => {
      const ok = scopeApi!.setApiBaseUrl("http://127.0.0.1:8000");
      expect(ok).toBe(true);
    });

    expect(screen.getByTestId("tok")).toHaveTextContent("empty");
    expect(Number(screen.getByTestId("epoch").textContent)).toBeGreaterThan(initialEpoch);
  });

  it("converges cleanly on same-tick setConnectionId, setToken, and setApiBaseUrl toggles", () => {
    let scopeApi: ReturnType<typeof useScope> | null = null;
    function Probe() {
      scopeApi = useScope();
      return (
        <div>
          <span data-testid="conn">{scopeApi.connectionId}</span>
          <span data-testid="tok">{scopeApi.token || "empty"}</span>
          <span data-testid="base">{scopeApi.apiBaseUrl}</span>
        </div>
      );
    }

    render(
      <ScopeProvider
        isProduction={false}
        initialConnectionId="A"
        initialToken="tok-init"
        autoFetchIdentity={false}
      >
        <Probe />
      </ScopeProvider>,
    );

    act(() => {
      scopeApi!.setConnectionId("B");
      scopeApi!.setConnectionId("A");
      scopeApi!.setToken("tok-b");
      scopeApi!.setToken("tok-init");
      scopeApi!.setApiBaseUrl("http://127.0.0.1:8000");
      scopeApi!.setApiBaseUrl("/api");
    });

    expect(screen.getByTestId("conn")).toHaveTextContent("A");
    expect(screen.getByTestId("tok")).toHaveTextContent("empty");
    expect(screen.getByTestId("base")).toHaveTextContent("/api");

    act(() => {
      scopeApi!.setToken("tok-1");
      scopeApi!.setToken("tok-2");
      scopeApi!.setToken("tok-1");
    });
    expect(screen.getByTestId("tok")).toHaveTextContent("tok-1");
  });

  it("does not re-fetch after 401 when enabled defaults to true and resumes only on new token or reload()", async () => {
    const fetcher = vi.fn(async () => {
      if (fetcher.mock.calls.length === 1 || fetcher.mock.calls.length === 2) {
        throw new TrsqlApiError("Yetkisiz", 401, "Oturum geçersiz");
      }
      return "ok-data";
    });

    let scopeApi: ReturnType<typeof useScope> | null = null;
    let reloadFn: (() => void) | null = null;

    function ResourceProbe() {
      scopeApi = useScope();
      const { state, reload } = useScopedResource<string>("res-401", fetcher);
      reloadFn = reload;
      return (
        <div>
          <span data-testid="res-status">{state.status}</span>
          <span data-testid="res-code">
            {state.status === "error" ? String(state.statusCode ?? "") : ""}
          </span>
          <span data-testid="res-data">
            {state.status === "ready" ? state.data : ""}
          </span>
          <span data-testid="tok">{scopeApi.token || "empty"}</span>
          <span data-testid="actor">{scopeApi.actor?.actorId ?? "none"}</span>
          <span data-testid="caps">{scopeApi.capabilities.join(",") || "none"}</span>
        </div>
      );
    }

    render(
      <ScopeProvider
        initialToken="expired-tok"
        initialActor={{
          actorId: "u1",
          tenantId: "t1",
          roles: ["analyst"],
          capabilities: ["schema:read"],
          policyRevision: "rev-1",
          sessionExpiresAt: null,
        }}
        autoFetchIdentity={false}
      >
        <ResourceProbe />
      </ScopeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("res-status")).toHaveTextContent("error");
    });
    // Wait a tick to ensure logout()'s epoch bump does not trigger a 2nd unauthenticated request.
    await act(async () => {
      await Promise.resolve();
    });

    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("res-status")).toHaveTextContent("error");
    expect(screen.getByTestId("res-code")).toHaveTextContent("401");
    expect(screen.getByTestId("tok")).toHaveTextContent("empty");
    expect(screen.getByTestId("actor")).toHaveTextContent("none");
    expect(screen.getByTestId("caps")).toHaveTextContent("none");

    // Explicit reload() clears the halt for one manual retry.
    act(() => {
      reloadFn!();
    });
    await waitFor(() => {
      expect(fetcher).toHaveBeenCalledTimes(2);
      expect(screen.getByTestId("res-status")).toHaveTextContent("error");
    });
    await act(async () => {
      await Promise.resolve();
    });
    expect(fetcher).toHaveBeenCalledTimes(2);

    // Providing a new non-empty token clears the 401 halt and resumes fetching.
    act(() => {
      scopeApi!.setToken("fresh-valid-tok");
    });
    await waitFor(() => {
      expect(screen.getByTestId("res-status")).toHaveTextContent("ready");
      expect(screen.getByTestId("res-data")).toHaveTextContent("ok-data");
    });
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it("still allows normal unauthenticated fetches and authStatus-gated resources", async () => {
    const publicFetcher = vi.fn(async () => "healthy");
    const privateFetcher = vi.fn(async () => "secret-payload");

    function Probe() {
      const { authStatus } = useScope();
      const pub = useScopedResource<string>("public-health", publicFetcher);
      const priv = useScopedResource<string>("private-data", privateFetcher, {
        enabled: authStatus === "authenticated",
      });
      return (
        <div>
          <span data-testid="pub">{pub.state.status}</span>
          <span data-testid="priv">{priv.state.status}</span>
        </div>
      );
    }

    render(
      <ScopeProvider autoFetchIdentity={false}>
        <Probe />
      </ScopeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("pub")).toHaveTextContent("ready");
    });
    expect(publicFetcher).toHaveBeenCalledTimes(1);
    expect(privateFetcher).not.toHaveBeenCalled();
    expect(screen.getByTestId("priv")).toHaveTextContent("idle");
  });
});
