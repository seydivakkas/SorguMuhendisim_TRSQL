import { useState } from "react";
import { type ServerActionResult, useServerAction } from "../utils/serverAction";
import type { SqlEditorState } from "../types/contracts";

interface SqlEditorProps {
  readonly state: SqlEditorState | null;
  readonly onSubmitForApproval?: (editedSql: string) => ServerActionResult;
  readonly onRequestExplainOnly?: (sql: string) => void;
}

export function SqlEditor({
  state,
  onSubmitForApproval,
  onRequestExplainOnly,
}: SqlEditorProps) {
  const [draftSql, setDraftSql] = useState<string>(state?.currentSql ?? "");
  const { note, inFlight, run, setLocalNote } = useServerAction();

  if (!state) {
    return (
      <section className="sql-editor-panel" aria-label="SQL Editörü ve Plan" role="region">
        <h2>SQL Editörü ve Plan</h2>
        <p data-testid="sql-editor-empty">Yüklü SQL adayı yok</p>
      </section>
    );
  }

  const effectiveReadOnly = state.readOnly || !state.canEditSql;
  const isDirty = draftSql.trim() !== state.originalSql.trim();
  const needsReapproval = isDirty || !state.hasValidApprovalToken;

  const handleSubmitCandidate = () => {
    if (!state.canEditSql || state.readOnly) {
      setLocalNote({
        phase: "failed",
        text: "Salt-okunur modda veya yetkisiz kullanıcıda SQL düzenlemesi gönderilemez.",
      });
      return;
    }
    if (!onSubmitForApproval || inFlight) {
      return;
    }
    const sql = draftSql;
    run(() => onSubmitForApproval(sql), {
      pending: "Düzenlenen SQL L6 doğrulama ve yeni onay için gönderildi; sunucu yanıtı bekleniyor.",
      confirmed: "Sunucu düzenlenen SQL'i yeni onay adayı olarak kaydetti.",
    });
  };

  return (
    <section className="sql-editor-panel" aria-label="SQL Editörü ve Plan" role="region">
      <header>
        <h2>SQL Editörü ve Plan</h2>
        {state.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </header>

      <label htmlFor="sql-editor-textarea">Doğrulanan SQL (Doğrudan çalıştırma kapalıdır)</label>
      <textarea
        id="sql-editor-textarea"
        data-testid="sql-editor-textarea"
        value={draftSql}
        readOnly={effectiveReadOnly}
        onChange={(e) => setDraftSql(e.target.value)}
        rows={6}
      />

      {needsReapproval && (
        <p role="alert" data-testid="sql-editor-reapproval-warning">
          SQL değiştirildi veya henüz onaylanmadı; yürütme için tam L6 doğrulama ve yeni onay gereklidir.
        </p>
      )}

      {note && (
        <p role={note.phase === "failed" ? "alert" : "status"} data-testid="sql-editor-notice" data-phase={note.phase}>
          {note.text}
        </p>
      )}

      <div className="sql-editor-actions">
        <button
          type="button"
          data-testid="sql-editor-explain-btn"
          disabled={!onRequestExplainOnly || !draftSql.trim()}
          onClick={() => onRequestExplainOnly?.(draftSql)}
        >
          EXPLAIN (ANALYZE Yok)
        </button>
        <button
          type="button"
          data-testid="sql-editor-submit-approval-btn"
          disabled={effectiveReadOnly || !draftSql.trim() || !onSubmitForApproval || inFlight}
          onClick={handleSubmitCandidate}
        >
          Yeni Adayı L6 Onayına Gönder
        </button>
      </div>

      {state.explainPlanText && (
        <pre data-testid="sql-editor-explain-output">{state.explainPlanText}</pre>
      )}
    </section>
  );
}
