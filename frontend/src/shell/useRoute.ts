import { useCallback, useEffect, useState } from "react";
import { normalizePath } from "./routes";

/**
 * Minimal History API router: direct URLs, refresh and back/forward work
 * without adding a router dependency (CR-UI-13). Only in-app paths are
 * pushed; nothing sensitive is ever placed in the URL.
 */
export function useRoute(): { readonly pathname: string; readonly navigate: (path: string) => void } {
  const [pathname, setPathname] = useState<string>(() => normalizePath(window.location.pathname));

  useEffect(() => {
    const onPop = () => setPathname(normalizePath(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = useCallback((path: string) => {
    const next = normalizePath(path);
    if (!next.startsWith("/") || next.startsWith("//")) {
      return;
    }
    if (next !== normalizePath(window.location.pathname)) {
      window.history.pushState(null, "", next);
    }
    setPathname(next);
  }, []);

  return { pathname, navigate };
}
