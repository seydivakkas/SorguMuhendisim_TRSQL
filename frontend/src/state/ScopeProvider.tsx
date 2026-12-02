import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { fetchAuthMe, TrsqlApiError } from "../api/client";
import type { AuthIdentity, DataSourceKind } from "../types/contracts";
import {
  emptyState,
  idleState,
  loadingState,
  mapApiErrorToResourceState,
  readyState,
  type ResourceState,
} from "./resourceState";

const HIGH_CONTRAST_STORAGE_KEY = "trsql.ui.highContrast";
const PRODUCTION_API_BASE = "/api";
const ALLOWED_DEV_HOSTNAMES = new Set([
  "127.0.0.1",
  "localhost",
  "::1",
  "[::1]",
]);

export type AuthStatus = "anonymous" | "loading" | "authenticated" | "error";

export function validateDevApiBaseUrl(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return PRODUCTION_API_BASE;
  }
  if (trimmed.includes("\\")) {
    return null;
  }
  if (trimmed.startsWith("/")) {
    if (trimmed.startsWith("//")) {
      return null;
    }
    try {
      const resolved = new URL(trimmed, "http://127.0.0.1");
      if (resolved.origin !== "http://127.0.0.1") {
        return null;
      }
    } catch {
      return null;
    }
    return trimmed === "/" ? "/" : trimmed.replace(/\/+$/, "");
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    if (parsed.username || parsed.password) {
      return null;
    }
    if (!ALLOWED_DEV_HOSTNAMES.has(parsed.hostname.toLowerCase())) {
      return null;
    }
    const cleanPath =
      parsed.pathname === "/" ? "" : parsed.pathname.replace(/\/+$/, "");
    return `${parsed.origin}${cleanPath}`;
  } catch {
    return null;
  }
}

function readInitialHighContrast(): boolean {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      return window.localStorage.getItem(HIGH_CONTRAST_STORAGE_KEY) === "true";
    }
  } catch {
    // Ignore storage access errors in restricted environments.
  }
  return false;
}

function persistHighContrast(enabled: boolean): void {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(
        HIGH_CONTRAST_STORAGE_KEY,
        enabled ? "true" : "false",
      );
    }
  } catch {
    // Ignore storage access errors in restricted environments.
  }
}

export interface ScopeContextValue {
  readonly token: string;
  readonly authStatus: AuthStatus;
  readonly authError: string | null;
  readonly actor: AuthIdentity | null;
  readonly capabilities: readonly string[];
  readonly apiBaseUrl: string;
  readonly apiBaseUrlError: string | null;
  readonly isProduction: boolean;
  readonly connectionId: string;
  readonly contextEpoch: number;
  readonly serverScopeRevision: string;
  readonly highContrast: boolean;
  readonly setToken: (next: string) => void;
  readonly logout: () => void;
  readonly setConnectionId: (next: string) => void;
  readonly setApiBaseUrl: (next: string) => boolean;
  readonly bumpEpoch: () => void;
  readonly setServerScopeRevision: (rev: string) => void;
  readonly setHighContrast: (enabled: boolean) => void;
  readonly registerAbort: (resourceKey: string) => AbortSignal;
  readonly abortResource: (resourceKey: string) => void;
  readonly isCurrentScope: (
    capturedEpoch: number,
    capturedRevision?: string,
  ) => boolean;
  readonly onScopePurge: (listener: () => void) => () => void;
  readonly refreshIdentity: () => Promise<void>;
  readonly hasCapability: (capability: string) => boolean;
}

const ScopeContext = createContext<ScopeContextValue | null>(null);

export interface ScopeProviderProps {
  readonly children: ReactNode;
  readonly initialConnectionId?: string;
  readonly initialApiBaseUrl?: string;
  readonly initialToken?: string;
  readonly initialActor?: AuthIdentity | null;
  readonly isProduction?: boolean;
  readonly autoFetchIdentity?: boolean;
}

export function ScopeProvider({
  children,
  initialConnectionId = "demo",
  initialApiBaseUrl,
  initialToken = "",
  initialActor = null,
  isProduction = import.meta.env.PROD,
  autoFetchIdentity = true,
}: ScopeProviderProps) {
  const resolvedInitialBase = useMemo(() => {
    if (isProduction) {
      return PRODUCTION_API_BASE;
    }
    const candidate =
      initialApiBaseUrl ??
      (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
      PRODUCTION_API_BASE;
    return validateDevApiBaseUrl(candidate) ?? PRODUCTION_API_BASE;
  }, [initialApiBaseUrl, isProduction]);

  const [token, setTokenState] = useState<string>(initialToken);
  const [actor, setActor] = useState<AuthIdentity | null>(initialActor);
  const [authStatus, setAuthStatus] = useState<AuthStatus>(
    initialActor
      ? "authenticated"
      : initialToken.trim() && autoFetchIdentity
        ? "loading"
        : "anonymous",
  );
  const [authError, setAuthError] = useState<string | null>(null);
  const [apiBaseUrl, setApiBaseUrlState] =
    useState<string>(resolvedInitialBase);
  const [apiBaseUrlError, setApiBaseUrlError] = useState<string | null>(null);
  const [connectionId, setConnectionIdState] =
    useState<string>(initialConnectionId);
  const [contextEpoch, setContextEpoch] = useState<number>(1);
  const [serverScopeRevision, setServerScopeRevisionState] = useState<string>(
    initialActor?.policyRevision ?? "",
  );
  const [highContrast, setHighContrastState] = useState<boolean>(
    readInitialHighContrast,
  );

  const epochRef = useRef<number>(1);
  const revisionRef = useRef<string>(initialActor?.policyRevision ?? "");
  const tokenRef = useRef<string>(initialToken);
  const apiBaseUrlRef = useRef<string>(resolvedInitialBase);
  const connectionIdRef = useRef<string>(initialConnectionId);
  const abortControllersRef = useRef<Map<string, AbortController>>(new Map());
  const purgeListenersRef = useRef<Set<() => void>>(new Set());

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute(
        "data-theme",
        highContrast ? "high-contrast" : "light",
      );
    }
    persistHighContrast(highContrast);
  }, [highContrast]);

  useEffect(() => {
    return () => {
      for (const ctrl of abortControllersRef.current.values()) {
        ctrl.abort();
      }
      abortControllersRef.current.clear();
    };
  }, []);

  const abortAllRequests = useCallback(() => {
    for (const ctrl of abortControllersRef.current.values()) {
      ctrl.abort();
    }
    abortControllersRef.current.clear();
  }, []);

  const invalidateScope = useCallback(
    (options?: {
      readonly clearAuth?: boolean;
      readonly nextRevision?: string;
    }) => {
      abortAllRequests();
      epochRef.current += 1;
      setContextEpoch(epochRef.current);

      if (options?.clearAuth) {
        tokenRef.current = "";
        setTokenState("");
        setActor(null);
        setAuthStatus("anonymous");
        setAuthError(null);
      }
      if (options?.nextRevision !== undefined) {
        revisionRef.current = options.nextRevision;
        setServerScopeRevisionState(options.nextRevision);
      }

      for (const listener of Array.from(purgeListenersRef.current)) {
        listener();
      }
    },
    [abortAllRequests],
  );

  const registerAbort = useCallback((resourceKey: string): AbortSignal => {
    const prev = abortControllersRef.current.get(resourceKey);
    if (prev) {
      prev.abort();
    }
    const controller = new AbortController();
    abortControllersRef.current.set(resourceKey, controller);
    return controller.signal;
  }, []);

  const abortResource = useCallback((resourceKey: string) => {
    const prev = abortControllersRef.current.get(resourceKey);
    if (prev) {
      prev.abort();
      abortControllersRef.current.delete(resourceKey);
    }
  }, []);

  const isCurrentScope = useCallback(
    (capturedEpoch: number, capturedRevision?: string): boolean => {
      if (capturedEpoch !== epochRef.current) {
        return false;
      }
      if (
        capturedRevision !== undefined &&
        capturedRevision !== revisionRef.current
      ) {
        return false;
      }
      return true;
    },
    [],
  );

  const onScopePurge = useCallback((listener: () => void): (() => void) => {
    purgeListenersRef.current.add(listener);
    return () => {
      purgeListenersRef.current.delete(listener);
    };
  }, []);

  const setToken = useCallback(
    (next: string) => {
      if (next === tokenRef.current) {
        return;
      }
      tokenRef.current = next;
      setActor(null);
      setAuthError(null);
      setAuthStatus(next.trim() ? "loading" : "anonymous");
      setTokenState(next);
      invalidateScope({ nextRevision: "" });
    },
    [invalidateScope],
  );

  const logout = useCallback(() => {
    invalidateScope({ clearAuth: true, nextRevision: "" });
  }, [invalidateScope]);

  const setConnectionId = useCallback(
    (next: string) => {
      const normalized = next.trim() || "demo";
      if (normalized === connectionIdRef.current) {
        return;
      }
      connectionIdRef.current = normalized;
      setConnectionIdState(normalized);
      invalidateScope();
    },
    [invalidateScope],
  );

  const setApiBaseUrl = useCallback(
    (next: string): boolean => {
      if (isProduction) {
        setApiBaseUrlError(
          "Üretim modunda API adresi '/api' olarak kilitlidir.",
        );
        return false;
      }
      const validated = validateDevApiBaseUrl(next);
      if (!validated) {
        setApiBaseUrlError(
          "Geçersiz API adresi: geliştirme modunda yalnızca '/api' veya yerel loopback (127.0.0.1 / localhost) adreslerine izin verilir.",
        );
        return false;
      }
      setApiBaseUrlError(null);
      if (validated === apiBaseUrlRef.current) {
        return true;
      }
      apiBaseUrlRef.current = validated;
      setApiBaseUrlState(validated);
      // Never replay an existing token across origins.
      invalidateScope({ clearAuth: true, nextRevision: "" });
      return true;
    },
    [invalidateScope, isProduction],
  );

  const bumpEpoch = useCallback(() => {
    invalidateScope();
  }, [invalidateScope]);

  const setServerScopeRevision = useCallback(
    (rev: string) => {
      if (rev === revisionRef.current) {
        return;
      }
      invalidateScope({ nextRevision: rev });
    },
    [invalidateScope],
  );

  const setHighContrast = useCallback((enabled: boolean) => {
    setHighContrastState(enabled);
  }, []);

  const verifyIdentity = useCallback(
    async (activeToken: string, baseUrl: string) => {
      const trimmed = activeToken.trim();
      if (!trimmed) {
        setActor(null);
        setAuthStatus("anonymous");
        setAuthError(null);
        return;
      }
      const capturedEpoch = epochRef.current;
      const signal = registerAbort("__auth_me__");
      setAuthStatus("loading");
      setAuthError(null);

      try {
        const identity = await fetchAuthMe(baseUrl, trimmed, signal);
        if (signal.aborted || capturedEpoch !== epochRef.current) {
          return;
        }
        setActor(identity);
        setAuthStatus("authenticated");
        setAuthError(null);
        if (
          revisionRef.current &&
          revisionRef.current !== identity.policyRevision
        ) {
          invalidateScope({ nextRevision: identity.policyRevision });
        } else if (!revisionRef.current && identity.policyRevision) {
          revisionRef.current = identity.policyRevision;
          setServerScopeRevisionState(identity.policyRevision);
        }
      } catch (err) {
        if (
          signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError")
        ) {
          return;
        }
        if (capturedEpoch !== epochRef.current) {
          return;
        }
        if (err instanceof TrsqlApiError && err.statusCode === 401) {
          invalidateScope({ clearAuth: true, nextRevision: "" });
          setAuthError(err.message);
          return;
        }
        setActor(null);
        setAuthStatus("error");
        setAuthError(
          err instanceof Error
            ? err.message
            : "Kimlik ve yetki bilgisi doğrulanamadı.",
        );
      }
    },
    [invalidateScope, registerAbort],
  );

  useEffect(() => {
    if (!autoFetchIdentity) {
      return;
    }
    if (!token.trim()) {
      return;
    }
    void verifyIdentity(token, apiBaseUrl);
  }, [apiBaseUrl, autoFetchIdentity, token, verifyIdentity]);

  const refreshIdentity = useCallback(async () => {
    await verifyIdentity(tokenRef.current, apiBaseUrlRef.current);
  }, [verifyIdentity]);

  const capabilities = useMemo(
    () => actor?.capabilities ?? [],
    [actor?.capabilities],
  );

  const hasCapability = useCallback(
    (capability: string): boolean => capabilities.includes(capability),
    [capabilities],
  );

  const value = useMemo<ScopeContextValue>(
    () => ({
      token,
      authStatus,
      authError,
      actor,
      capabilities,
      apiBaseUrl,
      apiBaseUrlError,
      isProduction,
      connectionId,
      contextEpoch,
      serverScopeRevision,
      highContrast,
      setToken,
      logout,
      setConnectionId,
      setApiBaseUrl,
      bumpEpoch,
      setServerScopeRevision,
      setHighContrast,
      registerAbort,
      abortResource,
      isCurrentScope,
      onScopePurge,
      refreshIdentity,
      hasCapability,
    }),
    [
      abortResource,
      actor,
      apiBaseUrl,
      apiBaseUrlError,
      authError,
      authStatus,
      bumpEpoch,
      capabilities,
      connectionId,
      contextEpoch,
      hasCapability,
      highContrast,
      isCurrentScope,
      isProduction,
      logout,
      onScopePurge,
      refreshIdentity,
      registerAbort,
      serverScopeRevision,
      setApiBaseUrl,
      setConnectionId,
      setHighContrast,
      setServerScopeRevision,
      setToken,
      token,
    ],
  );

  return (
    <ScopeContext.Provider value={value}>{children}</ScopeContext.Provider>
  );
}

export function useScope(): ScopeContextValue {
  const ctx = useContext(ScopeContext);
  if (!ctx) {
    throw new Error("useScope yalnızca ScopeProvider içinde kullanılabilir.");
  }
  return ctx;
}

export interface UseScopedResourceOptions<T> {
  readonly enabled?: boolean;
  readonly deps?: readonly unknown[];
  readonly isEmpty?: (data: T) => boolean;
  readonly source?: DataSourceKind;
  readonly getRevision?: (data: T) => string | null;
}

export interface UseScopedResourceResult<T> {
  readonly state: ResourceState<T>;
  readonly reload: () => void;
}

export function useScopedResource<T>(
  resourceKey: string,
  fetcher: (signal: AbortSignal) => Promise<T>,
  options: UseScopedResourceOptions<T> = {},
): UseScopedResourceResult<T> {
  const {
    enabled = true,
    deps = [],
    isEmpty,
    source = "live",
    getRevision,
  } = options;
  const {
    token,
    contextEpoch,
    serverScopeRevision,
    registerAbort,
    abortResource,
    isCurrentScope,
    onScopePurge,
    logout,
  } = useScope();

  const [state, setState] = useState<ResourceState<T>>(() => idleState<T>());
  const [reloadTick, setReloadTick] = useState(0);
  const seqRef = useRef(0);
  const dataRef = useRef<T | null>(null);
  const haltedAfter401Ref = useRef(false);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const isEmptyRef = useRef(isEmpty);
  isEmptyRef.current = isEmpty;
  const getRevisionRef = useRef(getRevision);
  getRevisionRef.current = getRevision;

  useEffect(() => {
    return onScopePurge(() => {
      seqRef.current += 1;
      dataRef.current = null;
      setState(idleState<T>());
    });
  }, [onScopePurge]);

  useEffect(() => {
    if (!enabled) {
      abortResource(resourceKey);
      seqRef.current += 1;
      dataRef.current = null;
      setState(idleState<T>());
      return;
    }

    if (token.trim() !== "") {
      haltedAfter401Ref.current = false;
    } else if (haltedAfter401Ref.current) {
      return;
    }

    const seq = ++seqRef.current;
    const capturedEpoch = contextEpoch;
    const capturedRevision = serverScopeRevision;
    const signal = registerAbort(resourceKey);

    setState(loadingState(dataRef.current));

    void fetcherRef
      .current(signal)
      .then((data) => {
        if (
          signal.aborted ||
          seq !== seqRef.current ||
          !isCurrentScope(capturedEpoch, capturedRevision)
        ) {
          return;
        }
        dataRef.current = data;
        const revision = getRevisionRef.current
          ? getRevisionRef.current(data)
          : capturedRevision || null;
        if (isEmptyRef.current && isEmptyRef.current(data)) {
          setState(
            emptyState<T>(undefined, {
              source,
              revision,
            }),
          );
          return;
        }
        setState(
          readyState(data, {
            source,
            revision,
          }),
        );
      })
      .catch((err) => {
        if (
          signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError")
        ) {
          return;
        }
        if (
          seq !== seqRef.current ||
          !isCurrentScope(capturedEpoch, capturedRevision)
        ) {
          return;
        }
        if (err instanceof TrsqlApiError && err.statusCode === 401) {
          haltedAfter401Ref.current = true;
          logout();
        }
        setState(mapApiErrorToResourceState<T>(err));
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    abortResource,
    contextEpoch,
    enabled,
    isCurrentScope,
    logout,
    registerAbort,
    reloadTick,
    resourceKey,
    serverScopeRevision,
    source,
    ...deps,
  ]);

  const reload = useCallback(() => {
    haltedAfter401Ref.current = false;
    setReloadTick((prev) => prev + 1);
  }, []);

  return { state, reload };
}
