"""Tests for V2/F6.11 isolated read-only CSV workspace import & security guards."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.core import AuthContext, Dialect, SQLCandidate, Verdict
from backend.core.errors import AuthorizationError
from backend.database_adapters import ImportSecurityError, import_csv_to_workspace
from backend.policy_engine import PolicyEngine
from backend.sql_validator import SQLValidator


def _admin_auth() -> AuthContext:
    return AuthContext(
        user_id="admin-1",
        tenant_id="tenant-acme",
        roles=("admin",),
        allowed_tables=("synthetic_sales",),
    )


def test_v2_t_f6_11_01_imports_synthetic_csv_to_isolated_readonly_sqlite(tmp_path: Path) -> None:
    """V2-T-F6.11-01: Synthetic CSV imports cleanly into an isolated temp SQLite workspace."""
    csv_bytes = b"id,city,amount\n1,Ankara,120.5\n2,Izmir,80.0\n"
    workspace = tmp_path / "imports"

    manifest, adapter = import_csv_to_workspace(
        auth=_admin_auth(),
        raw_bytes=csv_bytes,
        source_filename="sales_q1.csv",
        table_name="synthetic_sales",
        workspace_dir=workspace,
    )
    assert manifest.row_count == 2
    assert manifest.columns == ("id", "city", "amount")
    assert Path(manifest.workspace_db_path).parent == workspace.resolve()

    snap = adapter.introspect()
    auth = _admin_auth()
    report = SQLValidator().validate(
        SQLCandidate(
            sql="SELECT city, SUM(amount) AS total FROM synthetic_sales GROUP BY city ORDER BY city",
            dialect=Dialect.SQLITE,
            attempt=1,
            model_id="fake",
        ),
        snap,
        auth,
    )
    assert report.verdict is Verdict.APPROVED
    res = adapter.execute(PolicyEngine().approve(report, auth))
    assert res.rows == (("Ankara", 120.5), ("Izmir", 80.0))


def test_v2_t_f6_11_02_rejects_formula_macro_zip_bomb_and_non_admin(tmp_path: Path) -> None:
    """V2-T-F6.11-02: Formula cells, macro extensions, zip magic bytes, and non-admins fail."""
    workspace = tmp_path / "imports"

    with pytest.raises(ImportSecurityError):
        import_csv_to_workspace(
            auth=_admin_auth(),
            raw_bytes=b"id,note\n1,=CMD|' /C calc'!A0\n",
            source_filename="bad_formula.csv",
            table_name="synthetic_sales",
            workspace_dir=workspace,
        )

    with pytest.raises(ImportSecurityError):
        import_csv_to_workspace(
            auth=_admin_auth(),
            raw_bytes=b"id,name\n1,Alice\n",
            source_filename="macro_sheet.xlsm",
            table_name="synthetic_sales",
            workspace_dir=workspace,
        )

    with pytest.raises(ImportSecurityError):
        import_csv_to_workspace(
            auth=_admin_auth(),
            raw_bytes=b"PK\x03\x04\x14\x00\x00\x00zipbomb",
            source_filename="disguised.csv",
            table_name="synthetic_sales",
            workspace_dir=workspace,
        )

    non_admin = AuthContext(
        user_id="analyst-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("synthetic_sales",),
    )
    with pytest.raises(AuthorizationError):
        import_csv_to_workspace(
            auth=non_admin,
            raw_bytes=b"id,val\n1,10\n",
            source_filename="clean.csv",
            table_name="synthetic_sales",
            workspace_dir=workspace,
        )
