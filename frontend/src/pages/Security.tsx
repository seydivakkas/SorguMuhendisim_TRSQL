import { useEffect, useState } from "react";
import type { PolicyView } from "../types/contracts";

interface SecurityProps {
  readonly view: PolicyView | null;
  readonly onUpdateRoleMaxRows?: (roleName: string, nextMaxRows: number) => void;
  readonly externalError?: string | null;
}

export function Security({ view, onUpdateRoleMaxRows, externalError }: SecurityProps) {
  const [selectedRole, setSelectedRole] = useState<string>(view?.roles[0]?.roleName ?? "");
  const [maxRowsDraft, setMaxRowsDraft] = useState<string>("500");
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    setFeedback(null);
  }, [view]);

  useEffect(() => {
    if (!view || view.roles.length === 0) {
      setSelectedRole("");
      return;
    }
    const stillValid = view.roles.some((r) => r.roleName === selectedRole);
    const nextRole = stillValid ? selectedRole : view.roles[0].roleName;
    if (!stillValid) {
      setSelectedRole(nextRole);
    }
  }, [view, selectedRole]);

  if (!view) {
    return (
      <section className="security-panel" aria-label="Güvenlik ve Roller" role="region">
        <h2>Güvenlik ve Roller</h2>
        <p data-testid="security-empty">Politika verisi yok</p>
      </section>
    );
  }

  const handleRoleUpdate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!view.isAdmin) {
      setFeedback("Yönetici rolü olmadan politika güncellenemez (sunucu zorunlu doğrulaması).");
      return;
    }
    const trimmed = maxRowsDraft.trim();
    if (!/^\d+$/.test(trimmed)) {
      setFeedback("Maksimum satır pozitif bir tam sayı olmalıdır.");
      return;
    }
    const parsed = Number.parseInt(trimmed, 10);
    if (!Number.isSafeInteger(parsed) || parsed < 1 || !selectedRole) {
      setFeedback("Maksimum satır pozitif bir tam sayı olmalıdır.");
      return;
    }
    setFeedback(null);
    onUpdateRoleMaxRows?.(selectedRole, parsed);
  };

  return (
    <section className="security-panel" aria-label="Güvenlik ve Roller" role="region">
      <div className="security-header">
        <h2>Güvenlik ve Roller</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
        <p data-testid="server-authoritative-banner">{view.serverAuthoritativeNotice}</p>
      </div>

      {(externalError || feedback) && (
        <p role="alert" data-testid="security-feedback">
          {externalError ?? feedback}
        </p>
      )}

      <ul className="security-roles" data-testid="security-role-list">
        {view.roles.map((role) => (
          <li key={role.roleName} data-testid={`role-card-${role.roleName}`}>
            <strong>{role.roleName}</strong> · Tablolar: {role.allowedTables.join(", ") || "Yok"} ·
            Maskeli/Yasaklı: {role.deniedColumns.join(", ") || "Yok"} · Max Satır: {role.maxRows}
          </li>
        ))}
      </ul>

      {view.isAdmin ? (
        <form onSubmit={handleRoleUpdate} data-testid="role-policy-form">
          <select
            aria-label="Rol Seçin"
            value={selectedRole}
            onChange={(e) => setSelectedRole(e.target.value)}
            data-testid="role-select"
          >
            {view.roles.map((r) => (
              <option key={r.roleName} value={r.roleName}>
                {r.roleName}
              </option>
            ))}
          </select>
          <input
            type="number"
            aria-label="Maksimum Satır"
            value={maxRowsDraft}
            onChange={(e) => setMaxRowsDraft(e.target.value)}
            data-testid="max-rows-input"
          />
          <button type="submit" data-testid="policy-save-btn">
            Politikayı Güncelle
          </button>
        </form>
      ) : (
        <p data-testid="readonly-policy-note">
          Salt okunur görünüm: UI gizlemesi güvenlik kontrolü değildir; tüm mutasyonlar sunucuda
          yeniden doğrulanır.
        </p>
      )}

      <div className="paired-preview" data-testid="paired-scenario-preview">
        <h3>Yetkili / Yetkisiz Senaryo Önizlemesi</h3>
        <ul>
          {view.pairedScenarios.map((sc) => (
            <li key={sc.caseId} data-testid={`paired-case-${sc.caseId}`}>
              {sc.question} — Yetkili: <strong>{sc.authorizedVerdict}</strong> · Yetkisiz:{" "}
              <strong>{sc.unauthorizedVerdict}</strong>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
