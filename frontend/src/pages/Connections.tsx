import { useEffect, useState } from "react";
import type { ConnectionView } from "../types/contracts";

interface ConnectionsProps {
  readonly view: ConnectionView | null;
  readonly onSelectConnection?: (connectionId: string) => void;
  readonly onSubmitCreate?: (payload: {
    connectionId: string;
    dialect: string;
    secretRef: string;
  }) => void;
  readonly externalError?: string | null;
}

export function Connections({
  view,
  onSelectConnection,
  onSubmitCreate,
  externalError,
}: ConnectionsProps) {
  const [selectedId, setSelectedId] = useState<string>(view?.activeConnectionId ?? "");
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [draftId, setDraftId] = useState("");
  const [draftDialect, setDraftDialect] = useState("postgres");
  const [draftSecretRef, setDraftSecretRef] = useState("");

  useEffect(() => {
    setSelectedId(view?.activeConnectionId ?? "");
    setSelectionError(null);
  }, [view?.activeConnectionId, view?.connections]);

  if (!view) {
    return (
      <section className="connections-panel" aria-label="Bağlantı Yönetimi" role="region">
        <h2>Veritabanı Bağlantıları</h2>
        {externalError && (
          <p role="alert" data-testid="connection-selection-error">
            {externalError}
          </p>
        )}
        <p data-testid="connections-empty">Kayıtlı bağlantı verisi yok</p>
      </section>
    );
  }

  const handleSelect = (candidateId: string) => {
    const match = view.connections.find((c) => c.connectionId === candidateId && c.enabled);
    if (!match) {
      setSelectionError(`Bilinmeyen veya yetkisiz bağlantı ID seçilemez: ${candidateId}`);
      return;
    }
    setSelectionError(null);
    setSelectedId(match.connectionId);
    onSelectConnection?.(match.connectionId);
  };

  const handleCreate = (event: React.FormEvent) => {
    event.preventDefault();
    if (!view.canManageConnections || !draftId.trim() || !draftSecretRef.trim()) {
      return;
    }
    const submittedSecret = draftSecretRef.trim();
    setDraftSecretRef("");
    onSubmitCreate?.({
      connectionId: draftId.trim(),
      dialect: draftDialect,
      secretRef: submittedSecret,
    });
    setDraftId("");
  };

  return (
    <section className="connections-panel" aria-label="Bağlantı Yönetimi" role="region">
      <div className="connections-header">
        <h2>Veritabanı Bağlantıları</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <div data-testid="active-connection-id">
        Seçili Bağlantı: <strong>{selectedId || "Seçilmedi"}</strong>
      </div>

      {(externalError || selectionError) && (
        <p role="alert" data-testid="connection-selection-error">
          {externalError ?? selectionError}
        </p>
      )}

      <ul className="connection-list" data-testid="connection-list">
        {view.connections.map((conn) => (
          <li key={conn.connectionId} data-testid={`conn-item-${conn.connectionId}`}>
            <strong>{conn.connectionId}</strong> ({conn.dialect}) · Şemalar:{" "}
            {conn.allowedSchemas.join(", ")} · Sürüm: r{conn.revision} · Hazır:{" "}
            <span>{conn.ready === true ? "Evet" : conn.ready === false ? "Hayır" : "Ölçüm yok"}</span>
            <button
              type="button"
              disabled={!conn.enabled}
              onClick={() => handleSelect(conn.connectionId)}
              data-testid={`select-conn-${conn.connectionId}`}
            >
              Seç
            </button>
          </li>
        ))}
      </ul>

      <div className="connection-manual-select">
        <button
          type="button"
          data-testid="try-unknown-conn"
          onClick={() => handleSelect("unknown-db-999")}
        >
          Bilinmeyen Bağlantı Testi
        </button>
      </div>

      {view.canManageConnections && (
        <form onSubmit={handleCreate} data-testid="connection-create-form">
          <input
            aria-label="Bağlantı Kimliği"
            placeholder="conn-yeni"
            value={draftId}
            onChange={(e) => setDraftId(e.target.value)}
            data-testid="conn-id-input"
          />
          <select
            aria-label="Diyalekt"
            value={draftDialect}
            onChange={(e) => setDraftDialect(e.target.value)}
          >
            <option value="postgres">postgres</option>
            <option value="sqlite">sqlite</option>
          </select>
          <input
            type="password"
            aria-label="Gizli Referans"
            placeholder="Yalnız yazılabilir secret referansı"
            value={draftSecretRef}
            onChange={(e) => setDraftSecretRef(e.target.value)}
            data-testid="conn-secret-input"
          />
          <button type="submit" data-testid="conn-create-submit">
            Bağlantı Ekle
          </button>
        </form>
      )}
    </section>
  );
}
