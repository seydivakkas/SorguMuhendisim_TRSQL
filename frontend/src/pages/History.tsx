import { useState } from "react";
import type { HistoryView, ScopedHistoryItem } from "../types/contracts";

interface HistoryProps {
  readonly view: HistoryView | null;
  readonly onReloadItem?: (item: ScopedHistoryItem) => void;
  readonly onClearCache?: () => void;
  readonly onLogout?: () => void;
}

export function History({ view, onReloadItem, onClearCache, onLogout }: HistoryProps) {
  const [cleared, setCleared] = useState<boolean>(false);

  if (!view) {
    return (
      <section className="history-panel" aria-label="Sorgu Geçmişi" role="region">
        <h2>Sorgu Geçmişi</h2>
        <p data-testid="history-empty">Geçmiş oturumu yok</p>
      </section>
    );
  }

  const sessionRevokedOrLoggedOut = !view.sessionActive || view.roleRevoked || cleared;
  const visibleItems = sessionRevokedOrLoggedOut
    ? []
    : view.items.filter(
        (item) =>
          item.tenantId === view.currentTenantId &&
          item.userId === view.currentUserId &&
          !item.isExpired,
      );

  const handleClear = () => {
    setCleared(true);
    onClearCache?.();
  };

  const handleLogout = () => {
    setCleared(true);
    onLogout?.();
  };

  return (
    <section className="history-panel" aria-label="Sorgu Geçmişi" role="region">
      <header>
        <h2>Sorgu Geçmişi</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

      {sessionRevokedOrLoggedOut && (
        <p role="alert" data-testid="history-cache-cleared">
          Oturum sonlandırıldığı veya yetki iptal edildiği için geçmiş önbelleği temizlendi.
        </p>
      )}

      <div className="history-controls">
        <button type="button" data-testid="history-clear-btn" onClick={handleClear}>
          Önbelleği Temizle
        </button>
        <button type="button" data-testid="history-logout-btn" onClick={handleLogout}>
          Güvenli Çıkış (Önbelleği Sil)
        </button>
      </div>

      <ul data-testid="history-list">
        {visibleItems.map((item) => (
          <li key={item.requestId} data-testid={`history-item-${item.requestId}`}>
            <strong>{item.question}</strong> · <code>{item.connectionId}</code> ·{" "}
            <time>{item.executedAt}</time>
            <button
              type="button"
              data-testid={`history-reload-${item.requestId}`}
              disabled={!onReloadItem}
              onClick={() => onReloadItem?.(item)}
            >
              Güvenli Yeniden Aç
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
