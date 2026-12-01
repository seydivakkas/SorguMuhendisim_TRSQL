"""Isolated read-only local CSV/workspace importer with formula, macro, and zip-bomb checks (V2/F6.11)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import Field

from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError, TRSQLError
from backend.database_adapters.sqlite import SQLiteAdapter

_SAFE_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
_FORBIDDEN_EXTENSIONS = frozenset({".xlsm", ".xlsb", ".exe", ".bat", ".cmd", ".ps1", ".zip"})
_ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t=", "\r=")


class ImportSecurityError(TRSQLError):
    """Raised when an imported dataset violates formula, macro, zip-bomb, or size guards."""


class ImportManifest(Contract):
    """Provenance manifest for an isolated local workspace import."""

    import_id: str
    tenant_id: str
    table_name: str
    source_filename: str
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    columns: tuple[str, ...]
    row_count: int = Field(ge=0)
    workspace_db_path: str
    created_at: datetime


def _validate_identifier(name: str) -> str:
    cleaned = name.strip()
    if not _SAFE_IDENT_RE.fullmatch(cleaned):
        raise ImportSecurityError(f"Geçersiz veya güvensiz tablo/sütun adı: {name}")
    return cleaned


def _check_formula_cell(value: str) -> None:
    stripped = value.lstrip(" ")
    if stripped.startswith(_FORMULA_PREFIXES):
        raise ImportSecurityError("CSV/tablo hücresinde potansiyel formül/DDE enjeksiyonu tespit edildi.")
    upper = stripped.upper()
    if "CMD|" in upper or "=HYPERLINK(" in upper:
        raise ImportSecurityError("CSV/tablo hücresinde yasaklı komut/köprü ifadesi tespit edildi.")


def _infer_sql_type(values: list[str]) -> str:
    non_empty = [v.strip() for v in values if v.strip() != ""]
    if not non_empty:
        return "TEXT"
    if all(re.fullmatch(r"[0-9]+", v) for v in non_empty):
        return "INTEGER"
    try:
        for v in non_empty:
            float(v)
    except ValueError:
        return "TEXT"
    return "REAL"


def _coerce_value(raw: str, sql_type: str) -> str | int | float | None:
    s = raw.strip()
    if s == "":
        return None
    if sql_type == "INTEGER":
        return int(s)
    if sql_type == "REAL":
        return float(s)
    return raw


def import_csv_to_workspace(
    *,
    auth: AuthContext,
    raw_bytes: bytes,
    source_filename: str,
    table_name: str,
    workspace_dir: Path,
    max_bytes: int = 2_000_000,
    max_rows: int = 10_000,
    max_columns: int = 64,
    now: datetime | None = None,
) -> tuple[ImportManifest, SQLiteAdapter]:
    """Import synthetic/user CSV into an isolated temp SQLite file exposed via read-only SQLiteAdapter."""
    if "admin" not in {r.lower() for r in auth.roles}:
        raise AuthorizationError("Yerel dosya içe aktarma için yönetici (admin) rolü gereklidir.")

    suffix = Path(source_filename.strip()).suffix.lower()
    if suffix in _FORBIDDEN_EXTENSIONS:
        raise ImportSecurityError(f"Desteklenmeyen veya makro/arşiv riskli dosya uzantısı: {suffix}")
    if any(raw_bytes.startswith(sig) for sig in _ZIP_MAGIC):
        raise ImportSecurityError("Sıkıştırılmış arşiv / olası zip-bomb yükü reddedildi.")
    if len(raw_bytes) > max_bytes:
        raise ImportSecurityError(f"Dosya boyutu üst sınırı aşıyor ({len(raw_bytes)} > {max_bytes}).")

    safe_table = _validate_identifier(table_name)
    text = raw_bytes.decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ImportSecurityError("Boş CSV dosyası içe aktarılamaz.")

    raw_headers = rows[0]
    if not raw_headers or len(raw_headers) > max_columns:
        raise ImportSecurityError("Sütun sayısı geçersiz veya sınırı aşıyor.")
    headers = tuple(_validate_identifier(h) for h in raw_headers)
    if len(set(h.lower() for h in headers)) != len(headers):
        raise ImportSecurityError("Yinelenen sütun adları içe aktarılamaz.")

    data_rows = rows[1:]
    if len(data_rows) > max_rows:
        raise ImportSecurityError(f"Satır sayısı üst sınırı aşıyor ({len(data_rows)} > {max_rows}).")

    for r in data_rows:
        if len(r) != len(headers):
            raise ImportSecurityError("CSV satırındaki sütun sayısı başlıkla uyuşmuyor.")
        for cell in r:
            _check_formula_cell(cell)

    col_types = [_infer_sql_type([row[idx] for row in data_rows]) for idx in range(len(headers))]

    workspace_dir.mkdir(parents=True, exist_ok=True)
    import_id = uuid4().hex[:12]
    db_path = (workspace_dir / f"{auth.tenant_id}_{safe_table}_{import_id}.sqlite").resolve()
    if workspace_dir.resolve() not in db_path.parents:
        raise ImportSecurityError("Geçersiz çalışma alanı yolu.")

    col_defs = ", ".join(f'"{col}" {ctype}' for col, ctype in zip(headers, col_types, strict=True))
    placeholders = ", ".join("?" for _ in headers)
    quoted_cols = ", ".join(f'"{col}"' for col in headers)
    create_stmt = f'CREATE TABLE "{safe_table}" ({col_defs})'
    insert_stmt = f'INSERT INTO "{safe_table}" ({quoted_cols}) VALUES ({placeholders})'

    coerced_rows = [
        tuple(_coerce_value(row[idx], col_types[idx]) for idx in range(len(headers))) for row in data_rows
    ]

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(create_stmt)
        if coerced_rows:
            conn.executemany(insert_stmt, coerced_rows)
        conn.commit()
    finally:
        conn.close()

    digest = hashlib.sha256(raw_bytes).hexdigest()
    manifest = ImportManifest(
        import_id=import_id,
        tenant_id=auth.tenant_id,
        table_name=safe_table,
        source_filename=Path(source_filename).name,
        content_sha256=digest,
        columns=headers,
        row_count=len(coerced_rows),
        workspace_db_path=str(db_path),
        created_at=now or datetime.now(UTC),
    )
    return manifest, SQLiteAdapter(db_path)


__all__ = [
    "ImportManifest",
    "ImportSecurityError",
    "import_csv_to_workspace",
]
