import type { AuthStatus } from "../state/ScopeProvider";

export type NavGroupId =
  | "general"
  | "query"
  | "data"
  | "analytics"
  | "research"
  | "admin";

export type RouteId =
  | "overview"
  | "workspace"
  | "sql"
  | "history"
  | "connections"
  | "schema_explorer"
  | "schema_graph"
  | "knowledge"
  | "metrics_catalog"
  | "dashboard"
  | "benchmark"
  | "compare"
  | "runtime"
  | "security"
  | "audit"
  | "settings"
  | "forbidden"
  | "not_found";

export interface NavGroupMeta {
  readonly id: NavGroupId;
  readonly label: string;
}

export const NAV_GROUPS: readonly NavGroupMeta[] = [
  { id: "general", label: "Genel" },
  { id: "query", label: "Sorgulama" },
  { id: "data", label: "Veri & Semantik" },
  { id: "analytics", label: "Analitik" },
  { id: "research", label: "Araştırma" },
  { id: "admin", label: "Yönetim" },
];

export interface RouteDefinition {
  readonly id: RouteId;
  readonly path: string;
  readonly title: string;
  readonly navLabel: string;
  readonly group: NavGroupId | null;
  readonly f11Id: string | null;
  readonly requiresAuth: boolean;
  readonly requiredCapabilities: readonly string[];
  readonly showInNav: boolean;
}

export const DEFAULT_ROUTE = "/workspace";

export const STUDIO_ROUTES: readonly RouteDefinition[] = [
  {
    id: "overview",
    path: "/overview",
    title: "Genel Kontrol Paneli",
    navLabel: "Genel Bakış",
    group: "general",
    f11Id: "F11.01",
    requiresAuth: false,
    requiredCapabilities: [],
    showInNav: true,
  },
  {
    id: "workspace",
    path: "/workspace",
    title: "Türkçe SQL Çalışma Alanı",
    navLabel: "Sorgu Ekranı",
    group: "query",
    f11Id: "F11.02",
    requiresAuth: false,
    requiredCapabilities: [],
    showInNav: true,
  },
  {
    id: "sql",
    path: "/sql",
    title: "SQL Editörü ve Plan",
    navLabel: "SQL Editörü",
    group: "query",
    f11Id: "F11.06",
    requiresAuth: true,
    requiredCapabilities: ["sql:explain", "sql:read", "query:read"],
    showInNav: true,
  },
  {
    id: "history",
    path: "/history",
    title: "Sorgu Geçmişi",
    navLabel: "Sorgu Geçmişi",
    group: "query",
    f11Id: "F11.15",
    requiresAuth: true,
    requiredCapabilities: ["history:read"],
    showInNav: true,
  },
  {
    id: "connections",
    path: "/connections",
    title: "Veritabanı Bağlantıları",
    navLabel: "Bağlantılar",
    group: "data",
    f11Id: "F11.03",
    requiresAuth: true,
    requiredCapabilities: ["connections:read", "connections:manage", "workspace:read"],
    showInNav: true,
  },
  {
    id: "schema_explorer",
    path: "/schema/explorer",
    title: "Şema Gezgini",
    navLabel: "Şema Gezgini",
    group: "data",
    f11Id: "F11.05",
    requiresAuth: true,
    requiredCapabilities: ["schema:read"],
    showInNav: true,
  },
  {
    id: "schema_graph",
    path: "/schema/graph",
    title: "ER Şema Diyagramı",
    navLabel: "ER Diyagramı",
    group: "data",
    f11Id: "F11.04",
    requiresAuth: true,
    requiredCapabilities: ["schema:read"],
    showInNav: true,
  },
  {
    id: "knowledge",
    path: "/knowledge",
    title: "Kurumsal Bilgi Tabanı",
    navLabel: "Bilgi Tabanı",
    group: "data",
    f11Id: "F11.07",
    requiresAuth: true,
    requiredCapabilities: ["knowledge:read"],
    showInNav: true,
  },
  {
    id: "metrics_catalog",
    path: "/metrics-catalog",
    title: "KPI ve Metrik Yönetimi",
    navLabel: "Metrik Kataloğu",
    group: "data",
    f11Id: "F11.08",
    requiresAuth: true,
    requiredCapabilities: ["metrics_catalog:read", "metrics:read"],
    showInNav: true,
  },
  {
    id: "dashboard",
    path: "/dashboard",
    title: "Analitik Dashboard",
    navLabel: "Dashboard",
    group: "analytics",
    f11Id: "F11.14",
    requiresAuth: true,
    requiredCapabilities: ["dashboard:read"],
    showInNav: true,
  },
  {
    id: "benchmark",
    path: "/benchmark",
    title: "Benchmark Laboratuvarı",
    navLabel: "Benchmark",
    group: "research",
    f11Id: "F11.11",
    requiresAuth: true,
    requiredCapabilities: ["benchmark:read", "benchmarks:read"],
    showInNav: true,
  },
  {
    id: "compare",
    path: "/experiments/compare",
    title: "Deney Karşılaştırması",
    navLabel: "Karşılaştırma",
    group: "research",
    f11Id: "F11.12",
    requiresAuth: true,
    requiredCapabilities: ["compare:read", "benchmark:read", "benchmarks:read"],
    showInNav: true,
  },
  {
    id: "runtime",
    path: "/runtime",
    title: "Çalışma Zamanı ve VRAM Yönetimi",
    navLabel: "Çalışma Zamanı",
    group: "admin",
    f11Id: "F11.09",
    requiresAuth: true,
    requiredCapabilities: ["runtime:read"],
    showInNav: true,
  },
  {
    id: "security",
    path: "/security",
    title: "Güvenlik ve Roller",
    navLabel: "Güvenlik & Roller",
    group: "admin",
    f11Id: "F11.10",
    requiresAuth: true,
    requiredCapabilities: ["security:read", "security:manage"],
    showInNav: true,
  },
  {
    id: "audit",
    path: "/audit",
    title: "Denetim ve Gözlemlenebilirlik",
    navLabel: "Denetim",
    group: "admin",
    f11Id: "F11.13",
    requiresAuth: true,
    requiredCapabilities: ["audit:read", "audit:read_scoped", "audit:read_global"],
    showInNav: true,
  },
  {
    id: "settings",
    path: "/settings",
    title: "Ayarlar ve Çevrimdışı Dağıtım",
    navLabel: "Ayarlar",
    group: "admin",
    f11Id: "F11.16",
    requiresAuth: true,
    requiredCapabilities: ["settings:read", "release:manage", "release:approve"],
    showInNav: true,
  },
];

export const FORBIDDEN_ROUTE: RouteDefinition = {
  id: "forbidden",
  path: "/403",
  title: "Erişim Reddedildi (403)",
  navLabel: "Erişim Reddedildi",
  group: null,
  f11Id: null,
  requiresAuth: false,
  requiredCapabilities: [],
  showInNav: false,
};

export const NOT_FOUND_ROUTE: RouteDefinition = {
  id: "not_found",
  path: "/404",
  title: "Sayfa Bulunamadı (404)",
  navLabel: "Eşleşme Yok",
  group: null,
  f11Id: null,
  requiresAuth: false,
  requiredCapabilities: [],
  showInNav: false,
};

export function normalizePathname(rawPath: string): string {
  const withoutHash = rawPath.split("#")[0] ?? "/";
  const withoutQuery = withoutHash.split("?")[0] ?? "/";
  const trimmed = withoutQuery.trim();
  if (!trimmed || trimmed === "/") {
    return "/";
  }
  const collapsed = trimmed.replace(/\/+/g, "/");
  const withoutTrailing =
    collapsed.length > 1 ? collapsed.replace(/\/+$/, "") : collapsed;
  return withoutTrailing.startsWith("/")
    ? withoutTrailing
    : `/${withoutTrailing}`;
}

export interface RouteMatch {
  readonly pathname: string;
  readonly route: RouteDefinition;
  readonly isNotFound: boolean;
  readonly isForbidden: boolean;
}

export function matchRoute(rawPathname: string): RouteMatch {
  const normalized = normalizePathname(rawPathname);
  const effective = normalized === "/" ? DEFAULT_ROUTE : normalized;

  if (effective === "/403") {
    return {
      pathname: effective,
      route: FORBIDDEN_ROUTE,
      isNotFound: false,
      isForbidden: true,
    };
  }
  if (effective === "/404") {
    return {
      pathname: effective,
      route: NOT_FOUND_ROUTE,
      isNotFound: true,
      isForbidden: false,
    };
  }

  const found = STUDIO_ROUTES.find((r) => r.path === effective);
  if (found) {
    return {
      pathname: effective,
      route: found,
      isNotFound: false,
      isForbidden: false,
    };
  }

  return {
    pathname: effective,
    route: NOT_FOUND_ROUTE,
    isNotFound: true,
    isForbidden: false,
  };
}

export function hasRouteAccess(
  route: RouteDefinition,
  authStatus: AuthStatus,
  capabilities: readonly string[],
): boolean {
  if (!route.requiresAuth) {
    return true;
  }
  if (authStatus !== "authenticated") {
    return false;
  }
  if (route.requiredCapabilities.length === 0) {
    return true;
  }
  return route.requiredCapabilities.some((cap) => capabilities.includes(cap));
}

export function getNavGroupLabel(groupId: NavGroupId | null): string | null {
  if (!groupId) {
    return null;
  }
  return NAV_GROUPS.find((g) => g.id === groupId)?.label ?? null;
}
