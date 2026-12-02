"""Authorized Dashboard, Provenance, Drilldown, and CSV/XLSX/PDF Export service (Feature #7 / F11.14)."""

from __future__ import annotations

import base64
import hashlib
import threading
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from backend.auth import compute_policy_hash
from backend.core import (
    ApprovedQuery,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    DashboardDrilldownResponseDTO,
    DashboardKpiItemDTO,
    DashboardViewDTO,
    DashboardWidgetCardDTO,
    ExecutionResult,
    ExportResponseDTO,
    ResultReport,
    ScopedSchemaRef,
)
from backend.orchestration.plan_store import HitlPlanService
from backend.orchestration.studio_connections import StudioConnectionService
from backend.policy_engine import (
    ExportPolicyEnforcer,
    ExportRequest,
    build_drilldown_sql,
    extract_sql_table_names,
)
from backend.result_engine import (
    DashboardStore,
    DashboardWidgetRef,
    build_result_provenance,
    export_execution_result,
    format_tr_number,
    render_analytical_pdf_report,
)

_DEFAULT_EXPORT_ROLES = frozenset({"analyst", "steward", "operator", "exporter", "admin"})


class _StoredReportRecord:
    __slots__ = (
        "connection_id",
        "execution_result",
        "plan_hash",
        "policy_hash",
        "report",
        "request_id",
        "schema_hash",
        "source_tables",
        "tenant_id",
        "user_id",
    )

    def __init__(
        self,
        *,
        request_id: str,
        tenant_id: str,
        user_id: str,
        connection_id: str,
        plan_hash: str,
        schema_hash: str,
        policy_hash: str,
        source_tables: tuple[str, ...],
        report: ResultReport,
        execution_result: ExecutionResult,
    ) -> None:
        self.request_id = request_id
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.connection_id = connection_id
        self.plan_hash = plan_hash
        self.schema_hash = schema_hash
        self.policy_hash = policy_hash
        self.source_tables = source_tables
        self.report = report
        self.execution_result = execution_result


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _resolve_drill_target(level: str, scoped: ScopedSchemaRef, auth: AuthContext) -> tuple[str, str]:
    """Validate drilldown ``level`` against ``scoped`` and ``auth.denied_columns``."""
    raw = level.strip()
    if not raw:
        raise ValueError("Kırılım seviyesi boş olamaz.")

    denied_cols = {c.lower() for c in auth.denied_columns}
    allowed_tables = {t.lower() for t in auth.allowed_tables}
    scoped_table_map = {t.table_name.lower(): t for t in scoped.tables}
    for tbl in scoped.tables:
        scoped_table_map[tbl.qualified_name.lower()] = tbl

    if "." in raw:
        tbl_part, col_part = raw.rsplit(".", 1)
        base_tbl = tbl_part.rsplit(".", 1)[-1].lower()
        col_low = col_part.lower()
        if base_tbl not in allowed_tables or base_tbl not in scoped_table_map:
            raise AuthorizationError(f"Kırılım tablosu yetki kapsamı dışında: {tbl_part}")
        if (
            f"{base_tbl}.{col_low}" in denied_cols
            or f"{tbl_part.lower()}.{col_low}" in denied_cols
            or col_low in denied_cols
        ):
            raise AuthorizationError(f"Kırılım sütunu yetki kapsamı dışında: {raw}")
        tbl_obj = scoped_table_map[base_tbl]
        if not any(c.name.lower() == col_low for c in tbl_obj.columns):
            raise ValueError(f"Sütun bulunamadı: {raw}")
        return tbl_obj.table_name, col_part

    col_low = raw.lower()
    if any(d == col_low or d.endswith(f".{col_low}") for d in denied_cols):
        raise AuthorizationError(f"Kırılım sütunu yetki kapsamı dışında: {raw}")
    for tbl in scoped.tables:
        for col in tbl.columns:
            if col.name.lower() == col_low:
                return tbl.table_name, col.name
    raise ValueError(f"Geçerli kırılım sütunu bulunamadı: {raw}")


def _to_numeric(val: Any) -> float | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    return None


class DashboardService:
    """Manages authorized dashboards, validated HITL drilldowns, and server-granted exports."""

    def __init__(
        self,
        *,
        connections: StudioConnectionService,
        plan_service: HitlPlanService,
        audit_sink: AuditSink | None = None,
        dashboard_store: DashboardStore | None = None,
        export_enforcer: ExportPolicyEnforcer | None = None,
    ) -> None:
        self._connections = connections
        self._plans = plan_service
        self._audit = audit_sink
        self._dash_store = dashboard_store or DashboardStore()
        self._export_enforcer = export_enforcer or ExportPolicyEnforcer(
            required_export_roles=_DEFAULT_EXPORT_ROLES,
            audit_sink=audit_sink,
        )
        self._lock = threading.Lock()
        self._reports: dict[str, _StoredReportRecord] = {}
        self._latest_by_user: dict[tuple[str, str], _StoredReportRecord] = {}

    def record_execution(
        self,
        *,
        auth: AuthContext,
        request_id: UUID,
        connection_id: str,
        plan_hash: str,
        schema_hash: str,
        report: ResultReport,
        approved: ApprovedQuery,
        execution_result: ExecutionResult,
    ) -> None:
        source_tables = extract_sql_table_names(approved.sql, approved.dialect)
        rec = _StoredReportRecord(
            request_id=str(request_id),
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            plan_hash=plan_hash,
            schema_hash=schema_hash,
            policy_hash=compute_policy_hash(auth),
            source_tables=source_tables,
            report=report,
            execution_result=execution_result,
        )
        with self._lock:
            self._reports[rec.request_id] = rec
            self._latest_by_user[(auth.tenant_id, auth.user_id)] = rec

    def get_dashboard(
        self,
        auth: AuthContext,
        *,
        dashboard_id: str | None = None,
        now: datetime | None = None,
    ) -> DashboardViewDTO:
        """Return live authorized dashboard with provenance hashes and truncation safety."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & {"viewer", "analyst", "steward", "approver", "operator", "admin"}):
            raise AuthorizationError("Pano görüntüleme yetkiniz yok.")

        default_dash_id = f"dash-{auth.tenant_id}-{auth.user_id}"
        if dashboard_id is not None:
            clean_id = dashboard_id.strip()
            if not clean_id:
                raise ValueError("Pano kimliği boş olamaz.")
            if clean_id.lower().startswith("dash-") and clean_id != default_dash_id:
                raise AuthorizationError(
                    "Başka bir kullanıcıya veya kiracıya ait pano kimliğine erişim yetkiniz yok."
                )
            dash_id = clean_id
        else:
            dash_id = default_dash_id

        conn_view = self._connections.list_connections(auth)
        active_conn = conn_view.active_connection_id
        schema_hash = _sha256(f"{auth.tenant_id}:default-schema")
        scope_hash = _sha256(f"{auth.tenant_id}:{compute_policy_hash(auth)}")
        if active_conn:
            _, _, _, scoped = self._connections.resolve_scoped_schema(auth, active_conn)
            schema_hash = scoped.schema_hash
            scope_hash = scoped.scope_hash

        current_policy_hash = compute_policy_hash(auth)

        with self._lock:
            latest = self._latest_by_user.get((auth.tenant_id, auth.user_id))
            if latest is not None and (
                latest.policy_hash != current_policy_hash
                or latest.user_id != auth.user_id
                or latest.tenant_id != auth.tenant_id
            ):
                latest = None

        widgets: list[DashboardWidgetCardDTO] = []
        kpis: list[DashboardKpiItemDTO] = []
        plan_hash = _sha256(f"{dash_id}:{scope_hash}")

        if latest is not None:
            plan_hash = latest.plan_hash
            rep = latest.report
            labels = tuple(str(r[0]) for r in rep.rows if r)
            values = tuple(
                (_to_numeric(r[-1]) or 0.0) if len(r) >= 2 else float(idx + 1)
                for idx, r in enumerate(rep.rows)
                if r
            )
            total_sum = sum(values)
            kpis.append(
                DashboardKpiItemDTO(
                    metric_id=rep.metrics_used[0] if rep.metrics_used else "query_rows",
                    name=rep.title or "Son Sorgu Özeti",
                    version=1,
                    formatted_value=format_tr_number(total_sum if values else len(rep.rows)),
                    unit="TL" if values else "satır",
                    target_reference=None,
                )
            )
            widgets.append(
                DashboardWidgetCardDTO(
                    widget_id=f"w-{latest.request_id[:8]}",
                    title=rep.title or "Sorgu Sonucu",
                    chart_kind=rep.chart.kind,
                    labels=labels,
                    values=values,
                    truncated=rep.truncated,
                    grand_total_label=(
                        None if rep.truncated else f"Genel Toplam: {format_tr_number(total_sum)}"
                    ),
                    partial_total_label=(
                        f"Kısmi Toplam (kısaltılmış ilk {len(values)} satır): {format_tr_number(total_sum)}"
                        if rep.truncated
                        else None
                    ),
                    drillable_level=rep.columns[0] if rep.columns else None,
                )
            )
        else:
            widgets.append(
                DashboardWidgetCardDTO(
                    widget_id="w-overview-default",
                    title="Yetkili Veri Özeti",
                    chart_kind="table",
                    labels=("Yetkili Tablo Sayısı",),
                    values=(float(len(auth.allowed_tables)),),
                    truncated=False,
                    grand_total_label=f"Toplam: {len(auth.allowed_tables)} tablo",
                    partial_total_label=None,
                    drillable_level=None,
                )
            )

        # Register/refresh in DashboardStore under current scope
        self._dash_store.save_or_update(
            auth=auth,
            scope_hash=scope_hash,
            dashboard_id=dash_id,
            title=f"TRSQL Analitik Pano ({auth.tenant_id})",
            widgets=tuple(
                DashboardWidgetRef(
                    widget_id=w.widget_id,
                    title=w.title,
                    query_reference=plan_hash,
                    chart_kind=w.chart_kind,
                )
                for w in widgets
            ),
            allowed_roles=auth.roles,
            now=now,
        )
        refresh = self._dash_store.refresh(
            dashboard_id=dash_id,
            auth=auth,
            scope_hash=scope_hash,
            now=now,
        )
        can_export = bool(roles_lower & _DEFAULT_EXPORT_ROLES)
        return DashboardViewDTO(
            dashboard_id=refresh.dashboard_id,
            title=f"TRSQL Analitik Pano ({auth.tenant_id})",
            version=refresh.version,
            plan_hash=plan_hash,
            schema_hash=schema_hash,
            kpis=tuple(kpis),
            widgets=tuple(widgets),
            can_export=can_export,
        )

    def drilldown(
        self,
        auth: AuthContext,
        *,
        dashboard_id: str,
        widget_id: str,
        level: str,
        filter_value: str | None = None,
        direction: str = "drill_down",
        now: datetime | None = None,
    ) -> DashboardDrilldownResponseDTO:
        """Validate drilldown target against scoped schema and return an unexecuted HITL plan."""
        del widget_id
        clean_dash_id = dashboard_id.strip()
        if not clean_dash_id:
            raise ValueError("Pano kimliği boş olamaz.")
        default_dash_id = f"dash-{auth.tenant_id}-{auth.user_id}"
        if clean_dash_id.lower().startswith("dash-") and clean_dash_id != default_dash_id:
            raise AuthorizationError(
                "Başka bir kullanıcıya veya kiracıya ait pano üzerinde kırılım yapılamaz."
            )
        existing_dash = self._dash_store.get_definition(clean_dash_id)
        if existing_dash is not None and (
            existing_dash.tenant_id != auth.tenant_id or existing_dash.owner_user_id != auth.user_id
        ):
            raise AuthorizationError(
                "Başka bir kullanıcıya veya kiracıya ait pano üzerinde kırılım yapılamaz."
            )

        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & {"analyst", "steward", "approver", "operator", "admin"}):
            raise AuthorizationError("Kırılım sorgusu planlamak için analist veya üstü rol gerekir.")

        conn_view = self._connections.list_connections(auth)
        conn_id = conn_view.active_connection_id
        if not conn_id:
            raise AuthorizationError("Aktif veritabanı bağlantısı bulunamadı.")

        _, _, _, scoped = self._connections.resolve_scoped_schema(auth, conn_id)
        table_name, col_name = _resolve_drill_target(level, scoped, auth)

        sql = build_drilldown_sql(
            table_name=table_name,
            column_name=col_name,
            filter_value=filter_value,
            dialect=scoped.dialect,
        )

        plan_resp = self._plans.validate_edited_sql(
            auth=auth,
            connection_id=conn_id,
            sql=sql,
            now=now,
        )
        if plan_resp.status != "preview_ready":
            raise AuthorizationError(
                plan_resp.error_message or "Kırılım planı güvenlik doğrulamasından geçemedi."
            )

        dir_lit = "roll_up" if direction == "roll_up" else "drill_down"
        return DashboardDrilldownResponseDTO(
            plan_id=plan_resp.plan_id,
            request_id=plan_resp.request_id,
            version=plan_resp.version,
            plan_hash=plan_resp.plan_hash,
            scope_hash=plan_resp.scope_hash,
            policy_hash=plan_resp.policy_hash,
            sql_preview=plan_resp.sql_preview,
            preview=plan_resp.preview,
            status=plan_resp.status,
            clarification_questions=plan_resp.clarification_questions,
            error_message=plan_resp.error_message,
            dimension_table=table_name,
            target_column=col_name,
            direction=dir_lit,
        )

    def create_export(
        self,
        auth: AuthContext,
        *,
        report_ref: str,
        export_format: str,
        expected_policy_hash: str | None = None,
        now: datetime | None = None,
    ) -> ExportResponseDTO:
        """Issue live-reauthorized CSV/XLSX/PDF export with CSV formula sanitization."""
        ts = now or datetime.now(UTC)
        current_policy_hash = compute_policy_hash(auth)
        if expected_policy_hash is not None and expected_policy_hash != current_policy_hash:
            raise ConfigError("Politika özeti değişti; lütfen raporu yeniden yükleyip dışa aktarın.")

        with self._lock:
            rec = self._reports.get(report_ref)
        if rec is None or rec.tenant_id != auth.tenant_id or rec.user_id != auth.user_id:
            raise AuthorizationError("Dışa aktarılacak rapor bulunamadı veya kullanıcı/kiracı yetkiniz yok.")

        if rec.policy_hash != current_policy_hash:
            raise AuthorizationError(
                "Aktif yetki politikası değiştiği için bu rapor dışa aktarılamaz; sorguyu yeniden çalıştırın."
            )

        _, _, _, scoped = self._connections.resolve_scoped_schema(auth, rec.connection_id)
        if rec.schema_hash != scoped.schema_hash:
            raise AuthorizationError(
                "Şema kapsamı değiştiği için bu rapor dışa aktarılamaz; sorguyu yeniden çalıştırın."
            )
        allowed_tables = {t.lower() for t in auth.allowed_tables}
        for tbl in rec.source_tables:
            tbl_low = tbl.lower()
            base_tbl = tbl_low.rsplit(".", 1)[-1]
            if "." in tbl_low:
                matched = any(
                    t.qualified_name.lower() == tbl_low
                    or (t.schema_name is None and t.table_name.lower() == base_tbl)
                    for t in scoped.tables
                )
                allowed = tbl_low in allowed_tables or base_tbl in allowed_tables
            else:
                matched_tables = [t for t in scoped.tables if t.table_name.lower() == tbl_low]
                matched = bool(matched_tables)
                allowed = tbl_low in allowed_tables or any(
                    t.qualified_name.lower() in allowed_tables for t in matched_tables
                )
            if not matched or not allowed:
                raise AuthorizationError("Rapor yetki kapsamınız dışındaki tablolara erişiyor.")

        fmt_raw = export_format.strip().lower()
        fmt_norm: Literal["csv", "xlsx", "pdf"]
        if fmt_raw == "csv":
            fmt_norm = "csv"
        elif fmt_raw == "xlsx":
            fmt_norm = "xlsx"
        elif fmt_raw == "pdf":
            fmt_norm = "pdf"
        else:
            raise ValueError(f"Desteklenmeyen dışa aktarma biçimi: {export_format}")

        grant = self._export_enforcer.authorize_export(
            auth,
            ExportRequest(
                connection_id=rec.connection_id,
                tenant_id=auth.tenant_id,
                user_id=auth.user_id,
                export_format=fmt_norm,
                row_count=min(rec.execution_result.row_count, auth.max_rows),
                classification="internal",
                expires_at=ts + timedelta(minutes=5),
            ),
            now=ts,
        )

        if fmt_norm in {"csv", "xlsx"}:
            spreadsheet_fmt: Literal["csv", "xlsx"] = "csv" if fmt_norm == "csv" else "xlsx"
            artifact = export_execution_result(
                rec.execution_result,
                export_format=spreadsheet_fmt,
                authorized=grant.permitted,
                denied_columns=auth.denied_columns,
                max_rows=grant.max_rows_applied,
                filename_stem=f"trsql_{rec.request_id[:8]}",
            )
            inline = (
                artifact.content_bytes.decode("utf-8-sig")
                if fmt_norm == "csv"
                else base64.b64encode(artifact.content_bytes).decode("ascii")
            )
            return ExportResponseDTO(
                export_id=str(grant.grant_id),
                format=fmt_norm,
                filename=artifact.filename,
                content_type=artifact.media_type,
                row_count=artifact.row_count,
                sanitized_formula_cells=artifact.sanitized_formula_cells,
                truncated=artifact.truncated,
                policy_hash=current_policy_hash,
                expires_at=ts + timedelta(minutes=5),
                download_url=None,
                inline_content=inline,
            )

        provenance = build_result_provenance(
            rec.execution_result,
            request_id=rec.request_id,
            plan_hash=rec.plan_hash,
            schema_hash=rec.schema_hash,
            policy_hash=current_policy_hash,
            denied_columns=auth.denied_columns,
        )
        pdf_art = render_analytical_pdf_report(
            rec.execution_result,
            title=rec.report.title or "TRSQL Analitik Rapor",
            provenance=provenance,
            authorized=grant.permitted,
            denied_columns=auth.denied_columns,
            filename=f"trsql_{rec.request_id[:8]}.pdf",
            now=ts,
        )
        return ExportResponseDTO(
            export_id=str(grant.grant_id),
            format="pdf",
            filename=pdf_art.filename,
            content_type=pdf_art.media_type,
            row_count=pdf_art.row_count,
            sanitized_formula_cells=0,
            truncated=pdf_art.truncated,
            policy_hash=current_policy_hash,
            expires_at=ts + timedelta(minutes=5),
            download_url=None,
            inline_content=base64.b64encode(pdf_art.content_bytes).decode("ascii"),
        )


__all__ = ["DashboardService"]
