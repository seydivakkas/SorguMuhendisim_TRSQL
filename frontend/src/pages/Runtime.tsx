import { useEffect, useState } from "react";
import type { RuntimeProfileOption, RuntimeView } from "../types/contracts";

interface RuntimeProps {
  readonly runtime: RuntimeView | null;
  readonly onRequestSwap?: (targetProfileId: string) => void;
  readonly externalError?: string | null;
}

const SINGLE_MODEL_BUDGET_MIB = 8192;

function formatMib(val: number | null | undefined): string {
  if (typeof val !== "number") {
    return "Ölçüm yok";
  }
  return `${val} MiB`;
}

function canLoadSingleProfile(
  profile: RuntimeProfileOption,
  budgetMib: number,
  activeLeasePresent: boolean,
): { ok: boolean; reason: string | null } {
  if (!profile.licenseCompliant) {
    return { ok: false, reason: "Lisans uyumlu değil; profil yüklenemez." };
  }
  const effectiveBudget = Math.min(budgetMib, SINGLE_MODEL_BUDGET_MIB);
  if (profile.estimatedVramMib > effectiveBudget) {
    return {
      ok: false,
      reason: `VRAM bütçesi aşılıyor (${profile.estimatedVramMib} MiB > ${effectiveBudget} MiB).`,
    };
  }
  if (activeLeasePresent) {
    return {
      ok: false,
      reason: "8 GB tek-model sınırı: yeni model yüklemeden önce aktif kiralama serbest bırakılmalıdır.",
    };
  }
  return { ok: true, reason: null };
}

export function Runtime({ runtime, onRequestSwap, externalError }: RuntimeProps) {
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    setStatusMessage(null);
  }, [runtime]);

  if (!runtime) {
    return (
      <section className="runtime-panel" aria-label="Çalışma Zamanı ve VRAM Yönetimi" role="region">
        <h2>Çalışma Zamanı ve Model Yönetimi</h2>
        <p data-testid="runtime-empty">Ölçüm yok</p>
      </section>
    );
  }

  const effectiveBudget = Math.min(runtime.vramBudgetMib, SINGLE_MODEL_BUDGET_MIB);
  const queueText = typeof runtime.queueDepth === "number" ? String(runtime.queueDepth) : "Ölçüm yok";
  const hasActiveLease = runtime.activeLease !== null;

  const handleSwap = (profile: RuntimeProfileOption) => {
    if (!runtime.canSwapModel) {
      setStatusMessage("Model değiştirme yetkiniz yok.");
      return;
    }
    if (profile.profileId === runtime.activeProfileId) {
      setStatusMessage("Seçili profil zaten etkin.");
      return;
    }
    const guard = canLoadSingleProfile(profile, effectiveBudget, hasActiveLease);
    if (!guard.ok) {
      setStatusMessage(guard.reason);
      return;
    }
    setStatusMessage(`Model değişimi istendi: ${profile.displayName}`);
    onRequestSwap?.(profile.profileId);
  };

  return (
    <section className="runtime-panel" aria-label="Çalışma Zamanı ve VRAM Yönetimi" role="region">
      <div className="runtime-header">
        <h2>Çalışma Zamanı ve Model Yönetimi</h2>
        {runtime.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <div className="runtime-metrics">
        <div data-testid="runtime-active-profile">
          <span>Etkin Profil:</span>{" "}
          <strong>{runtime.activeProfileId ?? "Etkin model yok"}</strong>
        </div>
        <div data-testid="runtime-process-vram">
          <span>Süreç VRAM:</span> <strong>{formatMib(runtime.processVramMib)}</strong>
        </div>
        <div data-testid="runtime-device-vram">
          <span>Cihaz VRAM:</span> <strong>{formatMib(runtime.deviceVramMib)}</strong>
        </div>
        <div data-testid="runtime-vram-budget">
          <span>VRAM Bütçesi:</span> <strong>{effectiveBudget} MiB</strong>
        </div>
        <div data-testid="runtime-queue-depth">
          <span>Kuyruk Derinliği:</span> <strong>{queueText}</strong>
        </div>
        <div data-testid="runtime-lease">
          <span>Aktif Kiralama:</span>{" "}
          <strong>
            {runtime.activeLease
              ? `${runtime.activeLease.activeModelId} (${runtime.activeLease.holderTenantId})`
              : "Serbest"}
          </strong>
        </div>
      </div>

      {(externalError || statusMessage) && (
        <p role="alert" data-testid="runtime-status-message">
          {externalError ?? statusMessage}
        </p>
      )}

      <ul className="runtime-profiles" data-testid="runtime-profile-list">
        {runtime.availableProfiles.map((profile) => {
          const isCurrent = profile.profileId === runtime.activeProfileId;
          const guard = canLoadSingleProfile(profile, effectiveBudget, hasActiveLease);
          return (
            <li key={profile.profileId} data-testid={`profile-row-${profile.profileId}`}>
              <span>
                {profile.displayName} ({profile.estimatedVramMib} MiB)
              </span>
              <button
                type="button"
                disabled={!runtime.canSwapModel || isCurrent || !guard.ok}
                onClick={() => handleSwap(profile)}
                data-testid={`swap-btn-${profile.profileId}`}
              >
                {isCurrent ? "Etkin" : "Profile Geç"}
              </button>
              {!isCurrent && guard.reason && (
                <small data-testid={`guard-reason-${profile.profileId}`}>{guard.reason}</small>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
