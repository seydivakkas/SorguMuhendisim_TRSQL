"""Tests for V2/F9.07 authorized CSV/XLSX export and spreadsheet formula escaping."""

from __future__ import annotations

import csv
import io
import zipfile

import pytest

from backend.core import AuthorizationError, ExecutionResult
from backend.result_engine import export_execution_result


def test_v2_t_f9_07_01_csv_roundtrip_and_xlsx_cells_accurate() -> None:
    """V2-T-F9.07-01: CSV roundtrip and XLSX OOXML worksheet preserve authorized tabular data."""
    res = ExecutionResult(
        columns=("city", "net_sales"),
        rows=(("İstanbul", 125000), ("Ankara", 84500)),
    )
    csv_art = export_execution_result(res, export_format="csv", authorized=True)
    decoded = csv_art.content_bytes.decode("utf-8-sig")
    parsed_rows = list(csv.reader(io.StringIO(decoded)))
    assert parsed_rows == [["city", "net_sales"], ["İstanbul", "125000"], ["Ankara", "84500"]]

    xlsx_art = export_execution_result(res, export_format="xlsx", authorized=True)
    with zipfile.ZipFile(io.BytesIO(xlsx_art.content_bytes), "r") as zf:
        assert "xl/worksheets/sheet1.xml" in zf.namelist()
        sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
    for expected in (
        "<t>city</t>",
        "<t>net_sales</t>",
        "<t>İstanbul</t>",
        "<t>125000</t>",
        "<t>Ankara</t>",
        "<t>84500</t>",
    ):
        assert expected in sheet_xml


def test_v2_t_f9_07_02_formula_injection_escaped_and_unauthorized_blocked() -> None:
    """V2-T-F9.07-02: Formula payloads are escaped and unauthorized/denied exports are rejected."""
    malicious = ExecutionResult(
        columns=("note", "amount"),
        rows=(("=CMD('calc')", 10), ("+1+2", 20)),
    )
    csv_art = export_execution_result(malicious, export_format="csv", authorized=True)
    assert csv_art.sanitized_formula_cells == 2
    text = csv_art.content_bytes.decode("utf-8-sig")
    assert "'=CMD('calc')" in text
    assert "'+1+2" in text

    with pytest.raises(AuthorizationError):
        export_execution_result(malicious, export_format="csv", authorized=False)

    denied_res = ExecutionResult(columns=("city", "tc_kimlik"), rows=(("Ankara", "123"),))
    with pytest.raises(AuthorizationError):
        export_execution_result(
            denied_res,
            export_format="csv",
            authorized=True,
            denied_columns=("tc_kimlik",),
        )
