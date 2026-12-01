import { useState } from "react";
import { type ServerActionResult, useServerAction } from "../utils/serverAction";
import type { GovernanceStatus, KnowledgeDocItem, KnowledgeView } from "../types/contracts";

interface KnowledgeProps {
  readonly view: KnowledgeView | null;
  readonly onApproveDoc?: (docId: string) => ServerActionResult;
}

export function Knowledge({ view, onApproveDoc }: KnowledgeProps) {
  const [statusFilter, setStatusFilter] = useState<GovernanceStatus | "all">("all");
  const { note, inFlight, run, setLocalNote } = useServerAction();

  if (!view) {
    return (
      <section className="knowledge-panel" aria-label="Kurumsal Bilgi Tabanı" role="region">
        <h2>Kurumsal Bilgi Tabanı</h2>
        <p data-testid="knowledge-empty">Kayıtlı bilgi belgesi yok</p>
      </section>
    );
  }

  const visibleDocs = view.documents.filter((doc) => {
    if (doc.containsRawPii) {
      return false;
    }
    if (statusFilter !== "all" && doc.status !== statusFilter) {
      return false;
    }
    return true;
  });

  const handleApprove = (doc: KnowledgeDocItem) => {
    if (!view.canApprove) {
      setLocalNote({ phase: "failed", text: "Onay yetkiniz yok (sunucu tarafından reddedilir)." });
      return;
    }
    if (doc.authorId === view.currentUserId) {
      setLocalNote({ phase: "failed", text: "Kendi oluşturduğunuz belgeyi onaylayamazsınız (görev ayrılığı)." });
      return;
    }
    if (!onApproveDoc || inFlight) {
      return;
    }
    run(() => onApproveDoc(doc.docId), {
      pending: `Onay isteği gönderildi: ${doc.docId}. Sunucu yanıtı bekleniyor.`,
      confirmed: `Belge sunucuda onaylandı: ${doc.docId}.`,
    });
  };

  return (
    <section className="knowledge-panel" aria-label="Kurumsal Bilgi Tabanı" role="region">
      <header className="knowledge-header">
        <h2>Kurumsal Bilgi Tabanı</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

      <div className="knowledge-filters">
        <label htmlFor="kb-status-filter">Durum Filtresi:</label>
        <select
          id="kb-status-filter"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as GovernanceStatus | "all")}
          data-testid="kb-status-filter"
        >
          <option value="all">Tümü</option>
          <option value="approved">approved</option>
          <option value="review">review</option>
          <option value="draft">draft</option>
          <option value="retired">retired</option>
        </select>
      </div>

{note && (
        <p role={note.phase === "failed" ? "alert" : "status"} data-testid="knowledge-alert" data-phase={note.phase}>
          {note.text}
        </p>
      )}

      <ul className="knowledge-list" data-testid="knowledge-doc-list">
        {visibleDocs.map((doc) => {
          const isSelfAuthor = doc.authorId === view.currentUserId;
          const approveAllowed = view.canApprove && doc.status === "review" && !isSelfAuthor;
          return (
            <li key={doc.docId} data-testid={`kb-doc-${doc.docId}`}>
              <strong>{doc.title}</strong> · Kaynak: {doc.source} · Durum: {doc.status} · v
              {doc.version} · Özet Hash: {doc.contentHash.slice(0, 10)}
              <p>{doc.summary}</p>
              {doc.status === "review" && (
                <button
                  type="button"
                  disabled={!approveAllowed || !onApproveDoc || inFlight}
                  onClick={() => handleApprove(doc)}
                  data-testid={`approve-doc-${doc.docId}`}
                >
                  Onayla
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
