import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  DEFAULT_ROUTE,
  matchRoute,
  normalizePathname,
  type RouteDefinition,
} from "./routes";

export interface RouterContextValue {
  readonly pathname: string;
  readonly route: RouteDefinition;
  readonly isNotFound: boolean;
  readonly isForbidden: boolean;
  readonly navigate: (to: string) => void;
  readonly replace: (to: string) => void;
}

const RouterContext = createContext<RouterContextValue | null>(null);

function resolveInitialPathname(initialPath?: string): string {
  if (initialPath !== undefined) {
    const normalized = normalizePathname(initialPath);
    return normalized === "/" ? DEFAULT_ROUTE : normalized;
  }
  if (typeof window === "undefined") {
    return DEFAULT_ROUTE;
  }
  const current = normalizePathname(window.location.pathname);
  if (current === "/") {
    window.history.replaceState(null, "", DEFAULT_ROUTE);
    return DEFAULT_ROUTE;
  }
  return current;
}

export interface RouterProviderProps {
  readonly children: ReactNode;
  readonly initialPath?: string;
}

export function RouterProvider({ children, initialPath }: RouterProviderProps) {
  const [pathname, setPathname] = useState<string>(() =>
    resolveInitialPathname(initialPath),
  );

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    if (
      initialPath === undefined &&
      normalizePathname(window.location.pathname) === "/"
    ) {
      window.history.replaceState(null, "", DEFAULT_ROUTE);
      setPathname(DEFAULT_ROUTE);
    }

    const handlePopState = () => {
      const next = normalizePathname(window.location.pathname);
      if (next === "/") {
        window.history.replaceState(null, "", DEFAULT_ROUTE);
        setPathname(DEFAULT_ROUTE);
        return;
      }
      setPathname(next);
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [initialPath]);

  const navigate = useCallback((to: string) => {
    const normalized = normalizePathname(to);
    const target = normalized === "/" ? DEFAULT_ROUTE : normalized;
    if (typeof window !== "undefined") {
      if (normalizePathname(window.location.pathname) !== target) {
        window.history.pushState(null, "", target);
      }
    }
    setPathname(target);
  }, []);

  const replace = useCallback((to: string) => {
    const normalized = normalizePathname(to);
    const target = normalized === "/" ? DEFAULT_ROUTE : normalized;
    if (typeof window !== "undefined") {
      window.history.replaceState(null, "", target);
    }
    setPathname(target);
  }, []);

  const matched = useMemo(() => matchRoute(pathname), [pathname]);

  const value = useMemo<RouterContextValue>(
    () => ({
      pathname: matched.pathname,
      route: matched.route,
      isNotFound: matched.isNotFound,
      isForbidden: matched.isForbidden,
      navigate,
      replace,
    }),
    [
      matched.isForbidden,
      matched.isNotFound,
      matched.pathname,
      matched.route,
      navigate,
      replace,
    ],
  );

  return (
    <RouterContext.Provider value={value}>{children}</RouterContext.Provider>
  );
}

export function useRouter(): RouterContextValue {
  const ctx = useContext(RouterContext);
  if (!ctx) {
    throw new Error("useRouter yalnızca RouterProvider içinde kullanılabilir.");
  }
  return ctx;
}
