import { useState } from "react";
import type { QueryWorkspaceState } from "../types/contracts";

interface QueryWorkspaceProps {
  readonly state: QueryWorkspaceState | null;
  readonly onApprovePlan?: (planHash: string) => void;
  readonly onExecuteApproved?: (approvalTokenId: string) => void;
  readonly onCancelStale?: () => void;
}

export function QueryWorkspace({
  state,
  onApprovePlan,
  onExecuteApproved,
  onCancelStale,
}: QueryWorkspaceProps) {
  const [statusNote, setStatusNote] = useState<string | null>(null);

  if (!state) {
    return (
      <section className="workspace-panel" aria-label="Türkçe SQL Çalışma Alanı" role="region">
        <h2>Türkçe SQL Çalışma Alanı</h2>
        <p data-testid="workspace-empty">Aktif sorgu oturumu yok</p>
      </section>
    );
  }

  const canApprove =
    state.stage === "preview_ready" && !state.isStale && state.planHash !== null;
  const canExecuteApproved =
    state.stage === "approved" &&
    !state.isStale &&
    state.approvalTokenId !== null &&
    state.rejectionReason === null;

  const handleApprove = () => {
    if (!canApprove || !state.planHash) {
      setStatusNote("Eski veya geçersiz plan onaylanamaz.");
      return;
    }
    setStatusNote(`Plan onaylandı: ${state.planHash.slice(0, 12)}…`);
    onApprovePlan?.(state.planHash);
  };

  const handleExecute = () => {
    if (!canExecuteApproved || !state.approvalTokenId) {
      setStatusNote("Reddedilen veya eski (stale) plan yürütülemez.");
      return;
    }
    setStatusNote("Onaylı plan yürütülüyor.");
    onExecuteApproved?.(state.approvalTokenId);
  };

  return (
    <section className="workspace-panel" aria-label="Türkçe SQL Çalışma Alanı" role="region">
      <div className="workspace-header">
        <h2>Türkçe SQL Çalışma Alanı</h2>
        {state.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <p data-testid="workspace-stage">
        Durum: <strong>{state.stage}</strong> · Bağlantı: <code>{state.connectionId}</code>
      </p>

      {state.planHash && (
        <p data-testid="workspace-provenance">
          Plan Özeti: <code>{state.planHash}</code>
        </p>
      )}

      {(state.rejectionReason || state.isStale) && (
        <p role="alert" data-testid="workspace-blocked-banner">
          {state.rejectionReason || "Kapsam veya politika değiştiği için plan eski (stale)."}
        </p>
      )}

      {statusNote && <p data-testid="workspace-status-note">{statusNote}</p>}

      <div className="workspace-actions">
        <button
          type="button"
          data-testid="workspace-approve-btn"
          disabled={!canApprove}
          onClick={handleApprove}
        >
          Planı Onayla
        </button>
        <button
          type="button"
          data-testid="workspace-execute-btn"
          disabled={!canExecuteApproved}
          onClick={handleExecute}
        >
          Onaylı Planı Yürüt
        </button>
        {state.isStale && (
          <button
            type="button"
            data-testid="workspace-cancel-stale-btn"
            onClick={() => onCancelStale?.()}
          >
            Eski İsteği İptal Et
          </button>
        )}
      </div>

      {state.outcome?.report && (
        <article data-testid="workspace-report">
          <h3>{state.outcome.report.title}</h3>
          <p>{state.outcome.report.summary}</p>
        </article>
      )}
    </section>
  );
}
