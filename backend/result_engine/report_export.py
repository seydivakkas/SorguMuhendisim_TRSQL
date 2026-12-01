"""Offline deterministic PDF 1.4 analytical report generator with strict font & access checks (V2/F9.08)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import Field

from backend.core import AuthorizationError, ConfigError, Contract, ExecutionResult
from backend.result_engine.builder import format_tr_number
from backend.result_engine.kpi import KPICard
from backend.result_engine.provenance import ResultProvenance

_APPROVED_FONTS = frozenset({"Helvetica", "Helvetica-Bold", "Times-Roman", "Courier"})


class ReportArtifact(Contract):
    """Generated PDF report artifact with embedded provenance & verified numeric stream."""

    filename: str = Field(min_length=1)
    media_type: str = "application/pdf"
    font_name: str
    content_bytes: bytes
    page_count: int = Field(ge=1)
    row_count: int = Field(ge=0)
    plan_hash: str
    truncated: bool
    generated_at: datetime


def _escape_pdf_text(text: str) -> str:
    safe_ascii = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe_ascii.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _format_cell(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "Evet" if val else "Hayir"
    if isinstance(val, (int, float, Decimal)):
        return format_tr_number(val)
    return str(val)


def _build_pdf_document(lines: Sequence[str], *, font_name: str) -> bytes:
    """Assemble a valid single-page PDF 1.4 document using only stdlib primitives."""
    stream_cmds = ["BT", "/F1 10 Tf", "50 760 Td"]
    for idx, line in enumerate(lines):
        if idx > 0:
            stream_cmds.append("0 -14 Td")
        stream_cmds.append(f"({_escape_pdf_text(line)}) Tj")
    stream_cmds.append("ET")
    content_stream = ("\n".join(stream_cmds) + "\n").encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        f"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /{font_name} >>\nendobj\n".encode("ascii"),
        (
            f"5 0 obj\n<< /Length {len(content_stream)} >>\nstream\n".encode("ascii")
            + content_stream
            + b"endstream\nendobj\n"
        ),
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n").encode(
            "ascii"
        )
    )
    return bytes(buf)


def render_analytical_pdf_report(
    result: ExecutionResult,
    *,
    title: str,
    provenance: ResultProvenance,
    kpis: Sequence[KPICard] = (),
    font_name: str = "Helvetica",
    available_fonts: frozenset[str] = _APPROVED_FONTS,
    restricted_data: bool = False,
    authorized: bool = True,
    denied_columns: Iterable[str] = (),
    filename: str = "trsql_rapor.pdf",
    now: datetime | None = None,
) -> ReportArtifact:
    """Render deterministic numbers & lineage to local PDF; never falls back on missing font or auth."""
    if not authorized or restricted_data:
        raise AuthorizationError("Kısıtlı veya yetkisiz veri PDF raporuna aktarılamaz.")

    if font_name not in available_fonts:
        raise ConfigError(f"İstenen PDF yazı tipi bulunamadı ('{font_name}'); gizli fallback yasaktır.")

    denied_set = {d.strip().lower() for d in denied_columns if d.strip()}
    for col in result.columns:
        c_l = col.strip().lower()
        if c_l in denied_set or any(c_l.endswith(f".{d}") or d.endswith(f".{c_l}") for d in denied_set):
            raise AuthorizationError(f"Gizli sütun PDF raporuna eklenemez: {col}")

    lines: list[str] = [
        f"Rapor: {title}",
        f"Plan Hash: {provenance.plan_hash}",
        f"Schema Hash: {provenance.schema_hash}",
    ]
    if provenance.completeness_notice:
        lines.append(f"Uyari: {provenance.completeness_notice}")

    for kpi in kpis:
        target_part = (
            f" | Hedef: {format_tr_number(kpi.target_value)}" if kpi.target_value is not None else ""
        )
        lines.append(
            f"KPI {kpi.metric_name} (v{kpi.metric_version}): {kpi.formatted_value} {kpi.unit}{target_part}"
        )

    lines.append(" | ".join(result.columns))
    for row in result.rows:
        lines.append(" | ".join(_format_cell(cell) for cell in row))

    pdf_bytes = _build_pdf_document(lines, font_name=font_name)
    return ReportArtifact(
        filename=filename,
        font_name=font_name,
        content_bytes=pdf_bytes,
        page_count=1,
        row_count=result.row_count,
        plan_hash=provenance.plan_hash,
        truncated=result.truncated,
        generated_at=now or datetime.now(UTC),
    )


__all__ = [
    "ReportArtifact",
    "render_analytical_pdf_report",
]
