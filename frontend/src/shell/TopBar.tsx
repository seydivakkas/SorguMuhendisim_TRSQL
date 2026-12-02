import { useEffect, useState, type RefObject } from "react";
import { useScope } from "../state/ScopeProvider";
import type { ConnectionOption } from "../types/contracts";

export type HealthPillStatus =
  | "checking"
  | "online_ready"
  | "online_not_ready"
  | "online_health_only"
  | "offline";

export const DEFAULT_CONNECTIONS: readonly ConnectionOption[] = [
  {
    id: "demo",
    label: "demo (Yerel SQLite / Demo)",
    description: "Sentetik demo şeması",
  },
  {
    id: "erp_onprem",
    label: "erp_onprem (PostgreSQL 16)",
    description: "Kurum içi salt okunur ERP veritabanı",
  },
  {
    id: "erp_raporlama",
    label: "erp_raporlama (Analitik)",
    description: "Raporlama replikası",
  },
];

export interface TopBarProps {
  readonly connections?: readonly ConnectionOption[];
  readonly healthStatus: HealthPillStatus;
  readonly healthDetail: string;
  readonly onRefreshHealth: () => void;
  readonly navId: string;
  readonly navOpen: boolean;
  readonly onToggleNav: () => void;
  readonly navToggleRef: RefObject<HTMLButtonElement>;
}

export function TopBar({
  connections = DEFAULT_CONNECTIONS,
  healthStatus,
  healthDetail,
  onRefreshHealth,
  navId,
  navOpen,
  onToggleNav,
  navToggleRef,
}: TopBarProps) {
  const {
    connectionId,
    setConnectionId,
    token,
    setToken,
    logout,
    authStatus,
    authError,
    actor,
    apiBaseUrl,
    apiBaseUrlError,
    setApiBaseUrl,
    isProduction,
    highContrast,
    setHighContrast,
  } = useScope();

  const [showToken, setShowToken] = useState(false);
  const [customConnection, setCustomConnection] = useState(
    !connections.some((c) => c.id === connectionId),
  );
  const [apiUrlDraft, setApiUrlDraft] = useState(apiBaseUrl);

  useEffect(() => {
    setApiUrlDraft(apiBaseUrl);
  }, [apiBaseUrl]);

  useEffect(() => {
    if (connections.some((c) => c.id === connectionId)) {
      setCustomConnection(false);
    }
  }, [connectionId, connections]);

  const healthLabel = (() => {
    switch (healthStatus) {
      case "online_ready":
        return "API Çevrimiçi · Hazır";
      case "online_not_ready":
        return "API Çevrimiçi · Hazır Değil (503)";
      case "online_health_only":
        return "API Çevrimiçi";
      case "offline":
        return "API Erişilemiyor";
      case "checking":
      default:
        return "Kontrol Ediliyor…";
    }
  })();

  const healthIcon = (() => {
    switch (healthStatus) {
      case "online_ready":
      case "online_health_only":
        return "●";
      case "online_not_ready":
        return "▲";
      case "offline":
        return "■";
      case "checking":
      default:
        return "○";
    }
  })();

  const healthClass =
    healthStatus === "online_ready" || healthStatus === "online_health_only"
      ? "ok"
      : healthStatus === "online_not_ready"
        ? "warn"
        : healthStatus === "offline"
          ? "down"
          : "";

  const handleApiBaseUrlCommit = () => {
    if (!isProduction) {
      setApiBaseUrl(apiUrlDraft);
    }
  };

  return (
    <header className="studio-topbar topbar">
      <div className="topbar-inner">
        <div className="brand">
          <button
            ref={navToggleRef}
            type="button"
            className="btn btn-sm studio-nav-toggle"
            aria-expanded={navOpen}
            aria-controls={navId}
            aria-label={navOpen ? "Navigasyonu kapat" : "Navigasyonu aç"}
            onClick={onToggleNav}
            data-testid="studio-nav-toggle"
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 20 20"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M3 5h14M3 10h14M3 15h14"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
          </button>

          <div className="brand-mark" aria-hidden="true">
            TR
          </div>
          <div>
            <span className="brand-title">TRSQL — Sorgu Mühendisim</span>
            <p className="brand-subtitle">
              Kurum içi Türkçe NL2SQL · Deterministik sonuçlar · Çevrimdışı (KVKK)
            </p>
          </div>
        </div>

        <div className="header-controls">
          <div className="control-group">
            <label className="control-label" htmlFor="connection-select">
              Veritabanı Bağlantısı
            </label>
            <div className="input-row">
              {!customConnection ? (
                <select
                  id="connection-select"
                  className="select-input"
                  value={connectionId}
                  onChange={(e) => {
                    if (e.target.value === "__custom__") {
                      setCustomConnection(true);
                    } else {
                      setConnectionId(e.target.value);
                    }
                  }}
                >
                  {connections.map((conn) => (
                    <option key={conn.id} value={conn.id}>
                      {conn.label}
                    </option>
                  ))}
                  <option value="__custom__">Özel bağlantı kimliği…</option>
                </select>
              ) : (
                <>
                  <input
                    id="connection-select"
                    type="text"
                    className="text-input"
                    value={connectionId}
                    onChange={(e) => setConnectionId(e.target.value)}
                    placeholder="Örn: erp_prod"
                    aria-label="Özel bağlantı kimliği"
                  />
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => {
                      setCustomConnection(false);
                      if (!connections.some((c) => c.id === connectionId)) {
                        setConnectionId(connections[0]?.id ?? "demo");
                      }
                    }}
                  >
                    Liste
                  </button>
                </>
              )}
            </div>
          </div>

          <div className="control-group">
            <label className="control-label" htmlFor="bearer-token-input">
              Bearer Token
            </label>
            <div className="input-row">
              <input
                id="bearer-token-input"
                type={showToken ? "text" : "password"}
                className="text-input token-input"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Sunucu erişim belirteci"
                autoComplete="off"
                spellCheck={false}
              />
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setShowToken((prev) => !prev)}
                aria-label={showToken ? "Belirteci gizle" : "Belirteci göster"}
              >
                {showToken ? "Gizle" : "Göster"}
              </button>
            </div>
          </div>

          {!isProduction && (
            <div className="control-group">
              <label className="control-label" htmlFor="api-base-url">
                API Adresi (Geliştirme)
              </label>
              <div className="input-row">
                <input
                  id="api-base-url"
                  type="text"
                  className="text-input url-input"
                  value={apiUrlDraft}
                  onChange={(e) => {
                    const nextVal = e.target.value;
                    setApiUrlDraft(nextVal);
                    setApiBaseUrl(nextVal);
                  }}
                  onBlur={handleApiBaseUrlCommit}
                  placeholder="/api"
                />
              </div>
              {apiBaseUrlError && (
                <span className="control-error" data-testid="api-base-url-error">
                  {apiBaseUrlError}
                </span>
              )}
            </div>
          )}

          <div className="control-group">
            <span className="control-label">Durum</span>
            <button
              type="button"
              className={`health-pill ${healthClass}`}
              onClick={onRefreshHealth}
              title={healthDetail || "API sağlık durumunu yenile"}
              aria-live="polite"
              data-testid="topbar-health-pill"
            >
              <span aria-hidden="true">{healthIcon}</span>
              <span>{healthLabel}</span>
            </button>
          </div>

          <div className="control-group">
            <span className="control-label">Erişilebilirlik</span>
            <button
              type="button"
              className="btn btn-sm"
              aria-pressed={highContrast}
              onClick={() => setHighContrast(!highContrast)}
              data-testid="topbar-contrast-toggle"
            >
              Yüksek Kontrast: {highContrast ? "Açık" : "Kapalı"}
            </button>
          </div>

          <div className="control-group">
            <span className="control-label">Oturum</span>
            <div className="input-row" data-testid="topbar-identity">
              {actor ? (
                <>
                  <span className="badge info" data-testid="topbar-actor-badge">
                    {actor.actorId} · {actor.tenantId}
                  </span>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={logout}
                    data-testid="topbar-logout-btn"
                  >
                    Çıkış
                  </button>
                </>
              ) : authStatus === "loading" ? (
                <span className="badge" data-testid="topbar-auth-loading">
                  Doğrulanıyor…
                </span>
              ) : authStatus === "error" ? (
                <span
                  className="badge warn"
                  title={authError ?? undefined}
                  data-testid="topbar-auth-error"
                >
                  Doğrulanamadı
                </span>
              ) : (
                <span className="badge" data-testid="topbar-actor-anon">
                  Anonim
                </span>
              )}
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
