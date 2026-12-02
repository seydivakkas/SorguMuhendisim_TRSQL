import { useState } from "react";
import type { AuditView } from "../types/contracts";

interface AuditProps {
  readonly view: AuditView | null;
}

export function Audit({ view }: AuditProps) {
  const [stageFilter, setStageFilter] = useState<string>("all");

  if (!view) {
    return (
      <section className="audit-panel" aria-label="Denetim ve Gözlemlenebilirlik" role="region">
        <h2>Denetim ve Gözlemlenebilirlik</h2>
        <p data-testid="audit-empty">Denetim kaydı bulunamadı</p>
      </section>
    );
  }

  const sameTenantEvents = view.events.filter((ev) => ev.tenantId === view.currentTenantId);
  const blockedCrossTenantCount = view.events.length - sameTenantEvents.length;
  const stages = Array.from(new Set(sameTenantEvents.map((ev) => ev.stage)));
  const visibleEvents =
    stageFilter === "all"
      ? sameTenantEvents
      : sameTenantEvents.filter((ev) => ev.stage === stageFilter);

  return (
    <section className="audit-panel" aria-label="Denetim ve Gözlemlenebilirlik" role="region">
      <div className="audit-header">
        <h2>Denetim ve Gözlemlenebilirlik</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <p data-testid="audit-tenant-scope">
        Kiracı Kapsamı: <code>{view.currentTenantId}</code>
      </p>

      {blockedCrossTenantCount > 0 && (
        <p role="alert" data-testid="audit-cross-tenant-blocked">
          Yetkisiz kiracıya ait {blockedCrossTenantCount} olay güvenlik sınırı nedeniyle gizlendi.
        </p>
      )}

      {view.canViewGlobalMetrics ? (
        <div data-testid="audit-global-metrics">
          <span>
            Toplam İstek:{" "}
            {typeof view.globalRequestsTotal === "number"
              ? view.globalRequestsTotal
              : "Ölçüm yok"}
          </span>{" "}
          ·{" "}
          <span>
            Güvenlik İhlalleri:{" "}
            {typeof view.globalSecurityViolationsTotal === "number"
              ? view.globalSecurityViolationsTotal
              : "Ölçüm yok"}
          </span>
        </div>
      ) : (
        <p data-testid="audit-global-restricted">
          Küresel telemetri yalnızca yönetici (admin) rolüne açıktır.
        </p>
      )}

      <label htmlFor="audit-stage-filter">Aşama Filtresi</label>
      <select
        id="audit-stage-filter"
        data-testid="audit-stage-filter"
        value={stageFilter}
        onChange={(e) => setStageFilter(e.target.value)}
      >
        <option value="all">Tümü</option>
        {stages.map((st) => (
          <option key={st} value={st}>
            {st}
          </option>
        ))}
      </select>

      <ol data-testid="audit-timeline">
        {visibleEvents.map((ev) => {
          const safeText = ev.containsRawPrompt
            ? "Ham istem gizlilik politikası gereği maskelendi."
            : ev.sanitizedDetail;
          return (
            <li key={ev.eventId} data-testid={`audit-event-${ev.eventId}`}>
              <strong>{ev.stage}</strong> · {ev.status} · <code>{ev.requestId}</code> ·{" "}
              <time>{ev.timestamp}</time>
              <p>{safeText}</p>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
