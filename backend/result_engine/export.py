"""Authorized CSV & minimal OOXML (.xlsx) result exporter with formula injection defense (V2/F9.07)."""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable
from decimal import Decimal
from typing import Any, Literal
from xml.sax.saxutils import escape

from pydantic import Field

from backend.core import AuthorizationError, Contract, ExecutionResult

ExportArtifactFormat = Literal["csv", "xlsx"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class ExportArtifact(Contract):
    """Serialized CSV or XLSX payload bounded by RBAC authorization and formula sanitization."""

    export_format: ExportArtifactFormat
    filename: str = Field(min_length=1)
    media_type: str = Field(min_length=1)
    content_bytes: bytes
    row_count: int = Field(ge=0)
    sanitized_formula_cells: int = Field(ge=0)
    truncated: bool


def sanitize_spreadsheet_cell(value: Any) -> tuple[str, bool]:
    """Escape dangerous formula prefixes (``=,+,-,@,\\t,\\r``) in spreadsheet strings."""
    if value is None:
        return "", False
    if isinstance(value, bool):
        return ("TRUE" if value else "FALSE"), False
    if isinstance(value, (int, float, Decimal)):
        return str(value), False
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}", True
    return text, False


def _col_letter(idx_0: int) -> str:
    n = idx_0 + 1
    chars: list[str] = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(65 + rem))
    return "".join(reversed(chars))


def _build_minimal_xlsx_bytes(headers: tuple[str, ...], rows: list[list[str]]) -> bytes:
    """Build a valid OOXML .xlsx archive in memory using Python stdlib only."""
    buf = io.BytesIO()
    row_xml_parts: list[str] = []

    all_rows = [list(headers), *rows]
    for r_idx, row_vals in enumerate(all_rows, start=1):
        cells_xml: list[str] = []
        for c_idx, cell_text in enumerate(row_vals):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            escaped = escape(cell_text)
            cells_xml.append(f'<c r="{ref}" t="inlineStr"><is><t>{escaped}</t></is></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(row_xml_parts)}</sheetData>"
        "</worksheet>"
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Rapor" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)

    return buf.getvalue()


def export_execution_result(
    result: ExecutionResult,
    *,
    export_format: ExportArtifactFormat = "csv",
    authorized: bool = True,
    denied_columns: Iterable[str] = (),
    max_rows: int = 5000,
    filename_stem: str = "trsql_rapor",
) -> ExportArtifact:
    """Export authorized result rows to UTF-8 CSV or XLSX while neutralising formula payloads."""
    if not authorized:
        raise AuthorizationError("Dışa aktarma yetkisi reddedildi.")

    denied_set = {d.strip().lower() for d in denied_columns if d.strip()}
    for col in result.columns:
        c_l = col.strip().lower()
        if c_l in denied_set or any(c_l.endswith(f".{d}") or d.endswith(f".{c_l}") for d in denied_set):
            raise AuthorizationError(f"Yetkisiz/gizli sütun dışa aktarılamaz: {col}")

    bounded_rows = result.rows[:max_rows]
    truncated = result.truncated or len(result.rows) > max_rows

    sanitized_count = 0
    clean_headers: list[str] = []
    for col in result.columns:
        text, escaped = sanitize_spreadsheet_cell(col)
        if escaped:
            sanitized_count += 1
        clean_headers.append(text)

    clean_rows: list[list[str]] = []
    for row in bounded_rows:
        out_row: list[str] = []
        for val in row:
            text, escaped = sanitize_spreadsheet_cell(val)
            if escaped:
                sanitized_count += 1
            out_row.append(text)
        clean_rows.append(out_row)

    if export_format == "csv":
        sio = io.StringIO(newline="")
        writer = csv.writer(sio)
        writer.writerow(clean_headers)
        writer.writerows(clean_rows)
        payload = sio.getvalue().encode("utf-8-sig")
        return ExportArtifact(
            export_format="csv",
            filename=f"{filename_stem}.csv",
            media_type="text/csv; charset=utf-8",
            content_bytes=payload,
            row_count=len(clean_rows),
            sanitized_formula_cells=sanitized_count,
            truncated=truncated,
        )

    xlsx_bytes = _build_minimal_xlsx_bytes(tuple(clean_headers), clean_rows)
    return ExportArtifact(
        export_format="xlsx",
        filename=f"{filename_stem}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        content_bytes=xlsx_bytes,
        row_count=len(clean_rows),
        sanitized_formula_cells=sanitized_count,
        truncated=truncated,
    )


__all__ = [
    "ExportArtifact",
    "ExportArtifactFormat",
    "export_execution_result",
    "sanitize_spreadsheet_cell",
]
