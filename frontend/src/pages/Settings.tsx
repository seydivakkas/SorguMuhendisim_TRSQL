import { useEffect, useState } from "react";
import type { SettingsView } from "../types/contracts";

interface SettingsProps {
  readonly view: SettingsView | null;
  readonly onApproveRelease?: (releaseId: string) => void;
  readonly onTriggerRollback?: (rollbackTag: string) => void;
  readonly onToggleContrast?: (enabled: boolean) => void;
  readonly externalError?: string | null;
  readonly externalStatus?: string | null;
}

export function Settings({
  view,
  onApproveRelease,
  onTriggerRollback,
  onToggleContrast,
  externalError,
  externalStatus,
}: SettingsProps) {
  const [highContrast, setHighContrast] = useState<boolean>(view?.highContrastEnabled ?? false);

  useEffect(() => {
    if (view) {
      setHighContrast(view.highContrastEnabled);
    }
  }, [view]);

  if (!view) {
    return (
      <section className="settings-panel" aria-label="Ayarlar ve Çevrimdışı Dağıtım" role="region">
        <h2>Ayarlar ve Çevrimdışı Dağıtım</h2>
        <p data-testid="settings-empty">Sürüm yapılandırması yüklenmedi</p>
      </section>
    );
  }

  const blockingReasons: string[] = [];
  if (!view.offlineModeEnforced) blockingReasons.push("Çevrimdışı mod zorunlu değil");
  if (!view.wheelsVerified) blockingReasons.push("Yerel wheel varlıkları eksik");
  if (!view.modelsVerified) blockingReasons.push("Yerel model SHA-256 doğrulaması eksik");
  if (view.externalNetworkCalls > 0) blockingReasons.push("Dış ağ çağrısı tespit edildi");
  if (!view.securityGatePassed) blockingReasons.push("Güvenlik kapısı başarısız");
  if (view.scenariosTotal < 30 || view.scenariosPassed < view.scenariosTotal) {
    blockingReasons.push("30 sentetik/eski senaryo tamamlanmadı");
  }

  const releaseReady = blockingReasons.length === 0;

  const handleToggleContrast = () => {
    const next = !highContrast;
    setHighContrast(next);
    onToggleContrast?.(next);
  };

  return (
    <section
      className={`settings-panel${highContrast ? " high-contrast" : ""}`}
      aria-label="Ayarlar ve Çevrimdışı Dağıtım"
      role="region"
    >
      <div className="settings-header">
        <h2>Ayarlar ve Çevrimdışı Dağıtım</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <ul data-testid="settings-checks">
        <li>
          Sürüm: <strong>{view.version}</strong> (<code>{view.releaseId}</code>)
        </li>
        <li>Çevrimdışı Mod: {view.offlineModeEnforced ? "Aktif" : "Kapalı"}</li>
        <li>Dış Ağ Çağrıları: {view.externalNetworkCalls}</li>
        <li>
          Senaryo Kapsamı: {view.scenariosPassed}/{view.scenariosTotal}
        </li>
        <li>Geri Dönüş Etiketi: {view.rollbackTag}</li>
      </ul>

      {externalError && (
        <p role="alert" data-testid="settings-action-error">
          {externalError}
        </p>
      )}
      {externalStatus && (
        <p data-testid="settings-action-status">{externalStatus}</p>
      )}
      {blockingReasons.length > 0 && (
        <p role="alert" data-testid="settings-release-blocked">
          Sürüm engellendi: {blockingReasons.join("; ")}
        </p>
      )}

      <div className="settings-actions">
        <button
          type="button"
          data-testid="settings-contrast-btn"
          aria-pressed={highContrast}
          onClick={handleToggleContrast}
        >
          Yüksek Kontrast: {highContrast ? "Açık" : "Kapalı"}
        </button>
        <button
          type="button"
          data-testid="settings-release-btn"
          disabled={!releaseReady}
          onClick={() => onApproveRelease?.(view.releaseId)}
        >
          Çevrimdışı Sürümü Onayla
        </button>
        <button
          type="button"
          data-testid="settings-rollback-btn"
          disabled={!view.rollbackTag}
          onClick={() => onTriggerRollback?.(view.rollbackTag)}
        >
          Rollback Başlat ({view.rollbackTag})
        </button>
      </div>
    </section>
  );
}
