import type { QueryWorkspaceState } from "../types/contracts";
import { type ServerActionResult, useServerAction } from "../utils/serverAction";

interface QueryWorkspaceProps {
  readonly state: QueryWorkspaceState | null;
  readonly onApprovePlan?: (planHash: string) => ServerActionResult;
  readonly onExecuteApproved?: (approvalTokenId: string) => ServerActionResult;
  readonly onCancelStale?: () => void;
}

export function QueryWorkspace({
  state,
  onApprovePlan,
  onExecuteApproved,
  onCancelStale,
}: QueryWorkspaceProps) {
  const { note, inFlight, run, setLocalNote } = useServerAction();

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
    if (!canApprove || !state.planHash || !onApprovePlan) {
      setLocalNote({ phase: "failed", text: "Eski veya geçersiz plan onaylanamaz." });
      return;
    }
    const planHash = state.planHash;
    const short = planHash.slice(0, 12);
    run(() => onApprovePlan(planHash), {
      pending: `Plan onayı sunucuya gönderildi: ${short}… Yanıt bekleniyor.`,
      confirmed: `Plan sunucuda onaylandı: ${short}…`,
    });
  };

  const handleExecute = () => {
    if (!canExecuteApproved || !state.approvalTokenId || !onExecuteApproved) {
      setLocalNote({ phase: "failed", text: "Reddedilen veya eski (stale) plan yürütülemez." });
      return;
    }
    const tokenId = state.approvalTokenId;
    run(() => onExecuteApproved(tokenId), {
      pending: "Onaylı plan yürütme isteği gönderildi; sonuç sunucudan bekleniyor.",
      confirmed: "Sunucu onaylı planı yürüttü.",
    });
  };

  return (
    <section className="workspace-panel" aria-label="Türkçe SQL Çalışma Alanı" role="region">
      <header>
        <h2>Türkçe SQL Çalışma Alanı</h2>
        {state.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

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

      {note && (
        <p data-testid="workspace-status-note" data-phase={note.phase} role={note.phase === "failed" ? "alert" : "status"}>
          {note.text}
        </p>
      )}
      {(!onApprovePlan || !onExecuteApproved) && (
        <p data-testid="workspace-unavailable-note">Onay ve yürütme için sunucu bağlantısı bu sayfada etkin değil.</p>
      )}

      <div className="workspace-actions">
        <button
          type="button"
          data-testid="workspace-approve-btn"
          disabled={!canApprove || !onApprovePlan || inFlight}
          onClick={handleApprove}
        >
          Planı Onayla
        </button>
        <button
          type="button"
          data-testid="workspace-execute-btn"
          disabled={!canExecuteApproved || !onExecuteApproved || inFlight}
          onClick={handleExecute}
        >
          Onaylı Planı Yürüt
        </button>
        {state.isStale && onCancelStale && (
          <button
            type="button"
            data-testid="workspace-cancel-stale-btn"
            onClick={() => onCancelStale()}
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
