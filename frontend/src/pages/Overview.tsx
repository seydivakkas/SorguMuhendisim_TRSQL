import type { ComponentStatus, HealthView } from "../types/contracts";

interface OverviewProps {
  readonly health: HealthView | null;
  readonly onRefresh?: () => void;
  readonly loading?: boolean;
}

const STATUS_LABELS: Record<ComponentStatus, string> = {
  ok: "Hazır",
  degraded: "Kısıtlı",
  unavailable: "Erişilemiyor",
};

function formatStatusLabel(status: ComponentStatus | null | undefined): string {
  if (!status) {
    return "Bilinmiyor";
  }
  return STATUS_LABELS[status];
}

function formatReadiness(ready: boolean | null | undefined): string {
  if (ready === true) {
    return "Hazır";
  }
  if (ready === false) {
    return "Hazır Değil";
  }
  return "Ölçüm yok";
}

function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) {
    return "Ölçüm yok";
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return "Ölçüm yok";
  }
  return parsed.toLocaleString("tr-TR");
}

export function Overview({ health, onRefresh, loading }: OverviewProps) {
  const readyText = formatReadiness(health?.ready);
  const overallText = formatStatusLabel(health?.status);
  const queueText =
    health && typeof health.queueDepth === "number"
      ? String(health.queueDepth)
      : "Ölçüm yok";
  const modelText = health?.activeModelProfile?.trim() || "Ölçüm yok";
  const dbText = formatStatusLabel(health?.databaseStatus);
  const timeText = formatTimestamp(health?.checkedAt);

  return (
    <section
      className="overview-panel"
      aria-label="Sistem Genel Kontrol Paneli"
      role="region"
    >
      <div className="overview-header">
        <h2>Genel Kontrol Paneli</h2>
        <div className="input-row">
          {health?.isSyntheticFixture && (
            <span className="badge warn">Sentetik Test Verisi</span>
          )}
          {onRefresh && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={onRefresh}
              disabled={loading}
              data-testid="overview-refresh-btn"
            >
              Sağlığı Yenile
            </button>
          )}
        </div>
      </div>

      <div className="overview-cards">
        <div className="overview-card" data-testid="overview-readiness">
          <span className="overview-label">Hazır Olma Durumu</span>
          <strong className="overview-value">{readyText}</strong>
          <span className="overview-sub">Genel: {overallText}</span>
        </div>

        <div className="overview-card" data-testid="overview-queue">
          <span className="overview-label">Çıkarım Kuyruğu</span>
          <strong className="overview-value">{queueText}</strong>
        </div>

        <div className="overview-card" data-testid="overview-model">
          <span className="overview-label">Etkin Model Profili</span>
          <strong className="overview-value">{modelText}</strong>
        </div>

        <div className="overview-card" data-testid="overview-db">
          <span className="overview-label">Veritabanı Durumu</span>
          <strong className="overview-value">{dbText}</strong>
        </div>
      </div>

      <p className="overview-timestamp" data-testid="overview-checked-at">
        Son ölçüm zamanı: {timeText}
      </p>

      {health && health.components.length > 0 ? (
        <ul className="overview-components" aria-label="Bileşen Durumları">
          {health.components.map((comp) => (
            <li key={comp.name} data-testid={`component-${comp.name}`}>
              <span>{comp.name}</span>: <strong>{formatStatusLabel(comp.status)}</strong>
              {comp.message ? ` — ${comp.message}` : ""}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted-note" data-testid="overview-no-components">
          Bileşen ayrıntısı ölçümü yok.
        </p>
      )}
    </section>
  );
}
