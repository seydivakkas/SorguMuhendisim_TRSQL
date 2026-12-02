"""Tenant-scoped, PII-masked, paginated audit log query service (Feature #7 / F11.13)."""

from __future__ import annotations

from datetime import datetime

from backend.core import AuditEvent, AuditTimelineEventDTO, AuditViewDTO, AuthContext, AuthorizationError
from backend.observability import InMemoryAuditSink, MetricsCollector, mask_sensitive

_RAW_PROMPT_KEYS = frozenset({"question", "prompt", "raw_prompt", "user_prompt", "system_prompt"})


def _sanitize_event_detail(event: AuditEvent) -> str:
    if not event.details:
        return f"{event.stage}:{event.status}"
    parts: list[str] = []
    for key in sorted(event.details):
        if key.strip().lower() in _RAW_PROMPT_KEYS:
            continue
        val = mask_sensitive(str(event.details[key]))
        parts.append(f"{key}={val}")
    return mask_sensitive(", ".join(parts)) if parts else f"{event.stage}:{event.status}"


class AuditQueryService:
    """Queries audit events strictly isolated to ``auth.tenant_id`` with raw prompts removed."""

    def __init__(
        self,
        *,
        audit_sink: InMemoryAuditSink | None = None,
        metrics: MetricsCollector | None = None,
    ) -> None:
        self._sink = audit_sink
        self._metrics = metrics

    def query_audit(
        self,
        auth: AuthContext,
        *,
        requested_tenant_id: str | None = None,
        stage: str | None = None,
        status: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> AuditViewDTO:
        """Return paginated masked audit events for ``auth.tenant_id``; reject tenant override."""
        if requested_tenant_id is not None and requested_tenant_id.strip() != auth.tenant_id:
            raise AuthorizationError("Başka bir kiracıya ait denetim kayıtlarına erişilemez.")

        events_src = list(self._sink.events) if self._sink is not None else []
        filtered: list[AuditEvent] = []
        for idx, ev in enumerate(events_src):
            del idx
            if ev.tenant_id != auth.tenant_id:
                continue
            if stage and ev.stage != stage:
                continue
            if status and ev.status != status:
                continue
            if since is not None and ev.timestamp < since:
                continue
            if until is not None and ev.timestamp > until:
                continue
            filtered.append(ev)

        filtered.sort(key=lambda e: e.timestamp, reverse=True)
        page = filtered[offset : offset + limit]
        next_cursor = str(offset + limit) if (offset + limit) < len(filtered) else None

        dto_events = tuple(
            AuditTimelineEventDTO(
                event_id=f"ev-{ev.request_id.hex[:12]}-{idx}",
                request_id=str(ev.request_id),
                tenant_id=auth.tenant_id,
                stage=ev.stage,
                status=ev.status,
                timestamp=ev.timestamp,
                sanitized_detail=_sanitize_event_detail(ev),
                contains_raw_prompt=False,
            )
            for idx, ev in enumerate(page)
        )

        is_admin = "admin" in {r.lower() for r in auth.roles}
        global_reqs: int | None = None
        global_sec: int | None = None
        if is_admin and self._metrics is not None:
            snap = self._metrics.snapshot()
            global_reqs = snap.requests_total
            global_sec = snap.security_violations_total

        return AuditViewDTO(
            current_tenant_id=auth.tenant_id,
            can_view_global_metrics=is_admin,
            global_requests_total=global_reqs,
            global_security_violations_total=global_sec,
            events=dto_events,
            next_cursor=next_cursor,
        )


__all__ = ["AuditQueryService"]
