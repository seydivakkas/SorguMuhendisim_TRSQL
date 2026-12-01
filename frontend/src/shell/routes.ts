/**
 * Typed Studio route table (F11.01–F11.16).
 *
 * `availability` is the honest integration state of each page. A page is only
 * `live` when it talks to a real, authorized backend endpoint; otherwise it
 * renders its existing empty state plus the reason it is not connected yet.
 * Nothing here is fetched or faked.
 */

export type RouteGroup = "Genel" | "Sorgulama" | "Veri & Semantik" | "Analitik" | "Araştırma" | "Yönetim";

export type RouteAvailability =
  /** Wired to real backend endpoints. */
  | "live"
  /** Backend endpoints exist, but this page is not wired to them yet. */
  | "pending_wiring"
  /** Required backend contract does not exist; a change request is needed. */
  | "blocked";

export interface StudioRoute {
  readonly key: string;
  readonly path: string;
  readonly title: string;
  readonly group: RouteGroup;
  readonly taskId: string;
  readonly availability: RouteAvailability;
  /** Turkish explanation shown when the page is not live. */
  readonly note: string;
  /** Change-request IDs from the integration review that unblock the page. */
  readonly changeRequests: readonly string[];
}

export const STUDIO_ROUTES: readonly StudioRoute[] = [
  {
    key: "overview",
    path: "/overview",
    title: "Genel Bakış",
    group: "Genel",
    taskId: "F11.01",
    availability: "pending_wiring",
    note: "/health, /ready ve /ready/details mevcut; sayfa bağlantısı sonraki adımda yapılacak. Kuyruk, GPU ve model sağlığı sunucu yanıtında yok.",
    changeRequests: ["CR-UI-04"],
  },
  {
    key: "workspace",
    path: "/workspace",
    title: "Türkçe Sorgu",
    group: "Sorgulama",
    taskId: "F11.02",
    availability: "live",
    note: "Mevcut v1 çalışma alanı. Onaylı plan akışı sunucuda düzeltildi; onay paneli bağlantısı sonraki adımda.",
    changeRequests: ["CR-UI-01"],
  },
  {
    key: "sql",
    path: "/sql",
    title: "SQL Düzenleyici",
    group: "Sorgulama",
    taskId: "F11.06",
    availability: "blocked",
    note: "SQL düzenleme ve EXPLAIN için sunucu sözleşmesi yok. Düzenlenen SQL ancak yeni bir sunucu planı olarak onaya gidebilir.",
    changeRequests: ["CR-UI-01"],
  },
  {
    key: "history",
    path: "/history",
    title: "Geçmiş",
    group: "Sorgulama",
    taskId: "F11.15",
    availability: "pending_wiring",
    note: "Geçmiş yalnız tarayıcı belleğinde tutuluyor; sunucu tarafı kalıcı geçmiş sözleşmesi yok.",
    changeRequests: [],
  },
  {
    key: "connections",
    path: "/connections",
    title: "Bağlantılar",
    group: "Veri & Semantik",
    taskId: "F11.03",
    availability: "blocked",
    note: "Bağlantı kimlikleri sunucuda gerçek adaptöre bağlanıyor; kullanıcıya izinli bağlantıları listeleyen uç nokta henüz yok.",
    changeRequests: ["CR-UI-02", "CR-UI-03", "CR-UI-06"],
  },
  {
    key: "schema-graph",
    path: "/schema/graph",
    title: "Şema Grafiği",
    group: "Veri & Semantik",
    taskId: "F11.04",
    availability: "blocked",
    note: "Yetki kapsamlı şema okuma uç noktası yok. Yasaklı tablo ve sütunlar istemciye hiç gönderilmemeli.",
    changeRequests: ["CR-UI-05"],
  },
  {
    key: "schema-explorer",
    path: "/schema/explorer",
    title: "Şema Gezgini",
    group: "Veri & Semantik",
    taskId: "F11.05",
    availability: "blocked",
    note: "Yetki kapsamlı şema okuma uç noktası yok.",
    changeRequests: ["CR-UI-05"],
  },
  {
    key: "knowledge",
    path: "/knowledge",
    title: "Bilgi Tabanı",
    group: "Veri & Semantik",
    taskId: "F11.07",
    availability: "pending_wiring",
    note: "Kural ve sözlük onayı (/v1/governance/approvals) yalnız geliştirme modunda, bellek içi depoyla açık. Belge listesi uç noktası yok.",
    changeRequests: ["CR-UI-03"],
  },
  {
    key: "metrics-catalog",
    path: "/metrics-catalog",
    title: "Metrik Kataloğu",
    group: "Veri & Semantik",
    taskId: "F11.08",
    availability: "pending_wiring",
    note: "Metrik onayı (/v1/governance/approvals) yalnız geliştirme modunda açık. Katalog okuma uç noktası yok.",
    changeRequests: ["CR-UI-03"],
  },
  {
    key: "dashboard",
    path: "/dashboard",
    title: "Gösterge Paneli",
    group: "Analitik",
    taskId: "F11.14",
    availability: "pending_wiring",
    note: "Rapor verisi sorgu yanıtından gelir. Sunucu tarafı dışa aktarma (CSV/PDF) uç noktası yok.",
    changeRequests: ["CR-UI-08"],
  },
  {
    key: "audit",
    path: "/audit",
    title: "Denetim",
    group: "Analitik",
    taskId: "F11.13",
    availability: "blocked",
    note: "Kiracı kapsamlı, maskeli denetim okuma uç noktası yok.",
    changeRequests: ["CR-UI-07"],
  },
  {
    key: "runtime",
    path: "/runtime",
    title: "Çalışma Zamanı",
    group: "Araştırma",
    taskId: "F11.09",
    availability: "blocked",
    note: "Model profili, GPU kiralama ve bütçe için salt okunur uç nokta yok. Bilinmeyen değerler sıfır gösterilmez.",
    changeRequests: ["CR-UI-09"],
  },
  {
    key: "benchmark",
    path: "/benchmark",
    title: "Benchmark",
    group: "Araştırma",
    taskId: "F11.11",
    availability: "blocked",
    note: "Deney iş kuyruğu uç noktası yok. Gerçek GPU ve holdout koşuları G9 onayına kadar kapalı.",
    changeRequests: ["CR-UI-11"],
  },
  {
    key: "compare",
    path: "/experiments/compare",
    title: "Deney Karşılaştırma",
    group: "Araştırma",
    taskId: "F11.12",
    availability: "blocked",
    note: "Manifest ve kanıt okuma uç noktası yok.",
    changeRequests: ["CR-UI-11"],
  },
  {
    key: "security",
    path: "/security",
    title: "Güvenlik Politikası",
    group: "Yönetim",
    taskId: "F11.10",
    availability: "blocked",
    note: "Politika okuma ve güncelleme uç noktası yok.",
    changeRequests: ["CR-UI-10"],
  },
  {
    key: "settings",
    path: "/settings",
    title: "Ayarlar",
    group: "Yönetim",
    taskId: "F11.16",
    availability: "pending_wiring",
    note: "Sürüm onayı ve geri alma arayüzden tetiklenmez; yalnız yerel görünüm ayarları bağlanabilir.",
    changeRequests: ["CR-UI-12"],
  },
];

export const DEFAULT_PATH = "/workspace";

export const ROUTE_GROUPS: readonly RouteGroup[] = [
  "Genel",
  "Sorgulama",
  "Veri & Semantik",
  "Analitik",
  "Araştırma",
  "Yönetim",
];

/** Normalize a pathname: strip trailing slashes, keep "/" as root. */
export function normalizePath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, "");
  return trimmed === "" ? "/" : trimmed;
}

/** Resolve a pathname to a route; `/` maps to the default route, unknown paths to null. */
export function matchRoute(pathname: string): StudioRoute | null {
  const path = normalizePath(pathname);
  const target = path === "/" ? DEFAULT_PATH : path;
  return STUDIO_ROUTES.find((r) => r.path === target) ?? null;
}
