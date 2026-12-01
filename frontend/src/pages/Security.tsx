import { useState } from "react";
import { type ServerActionResult, useServerAction } from "../utils/serverAction";
import type { PolicyView } from "../types/contracts";

interface SecurityProps {
  readonly view: PolicyView | null;
  readonly onUpdateRoleMaxRows?: (roleName: string, nextMaxRows: number) => ServerActionResult;
}

export function Security({ view, onUpdateRoleMaxRows }: SecurityProps) {
  const [selectedRole, setSelectedRole] = useState<string>(view?.roles[0]?.roleName ?? "");
  const [maxRowsDraft, setMaxRowsDraft] = useState<string>("500");
  const { note, inFlight, run, setLocalNote } = useServerAction();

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
      setLocalNote({
        phase: "failed",
        text: "Yönetici rolü olmadan politika güncellenemez (sunucu zorunlu doğrulaması).",
      });
      return;
    }
    const parsed = Number.parseInt(maxRowsDraft, 10);
    if (!Number.isFinite(parsed) || parsed < 1 || !selectedRole || !onUpdateRoleMaxRows || inFlight) {
      return;
    }
    const role = selectedRole;
    run(() => onUpdateRoleMaxRows(role, parsed), {
      pending: `Sunucu politika güncellemesi istendi: ${role} (${parsed} satır). Yanıt bekleniyor.`,
      confirmed: `Sunucu politikayı güncelledi: ${role} (${parsed} satır).`,
    });
  };

  return (
    <section className="security-panel" aria-label="Güvenlik ve Roller" role="region">
      <header className="security-header">
        <h2>Güvenlik ve Roller</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
        <p data-testid="server-authoritative-banner">{view.serverAuthoritativeNotice}</p>
      </header>

{note && (
        <p role={note.phase === "failed" ? "alert" : "status"} data-testid="security-feedback" data-phase={note.phase}>
          {note.text}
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
