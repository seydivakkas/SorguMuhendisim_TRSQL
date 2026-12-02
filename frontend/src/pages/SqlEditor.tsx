import { useEffect, useState } from "react";
import type { SqlEditorState } from "../types/contracts";

interface SqlEditorProps {
  readonly state: SqlEditorState | null;
  readonly onSubmitForApproval?: (editedSql: string) => void;
  readonly onRequestExplainOnly?: (sql: string) => void;
  readonly externalError?: string | null;
}

export function SqlEditor({
  state,
  onSubmitForApproval,
  onRequestExplainOnly,
  externalError,
}: SqlEditorProps) {
  const [draftSql, setDraftSql] = useState<string>(state?.currentSql ?? "");
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    setDraftSql(state?.currentSql ?? "");
    setNotice(null);
  }, [state?.currentSql, state?.originalSql]);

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
      setNotice("Salt-okunur modda veya yetkisiz kullanıcıda SQL düzenlemesi gönderilemez.");
      return;
    }
    setNotice("Düzenlenen SQL L6 doğrulama ve yeni onay sürecine gönderildi.");
    onSubmitForApproval?.(draftSql);
  };

  return (
    <section className="sql-editor-panel" aria-label="SQL Editörü ve Plan" role="region">
      <div className="sql-editor-header">
        <h2>SQL Editörü ve Plan</h2>
        {state.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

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
        <p role="status" data-testid="sql-editor-reapproval-warning">
          SQL değiştirildi veya henüz onaylanmadı; yürütme için tam L6 doğrulama ve yeni onay gereklidir.
        </p>
      )}

      {externalError && (
        <p role="alert" data-testid="sql-editor-error">
          {externalError}
        </p>
      )}
      {notice && <p data-testid="sql-editor-notice">{notice}</p>}

      <div className="sql-editor-actions">
        <button
          type="button"
          data-testid="sql-editor-explain-btn"
          onClick={() => onRequestExplainOnly?.(draftSql)}
        >
          EXPLAIN (ANALYZE Yok)
        </button>
        <button
          type="button"
          data-testid="sql-editor-submit-approval-btn"
          disabled={effectiveReadOnly || !draftSql.trim()}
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
