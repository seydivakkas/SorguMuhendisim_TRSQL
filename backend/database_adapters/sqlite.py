from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from backend.core.contracts import (
    ApprovedQuery,
    AuthContext,
    ColumnInfo,
    Dialect,
    ExecutionResult,
    ForeignKey,
    SchemaSnapshot,
    TableInfo,
)
from backend.core.errors import ExecutionError

# Actions the SQLite authorizer lets through; everything else is denied.
_ALLOWED_ACTIONS = frozenset({
    sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE,
})  # fmt: skip


# Upper bound for any single string/blob value produced while executing a query.
_MAX_VALUE_BYTES = 10_000_000


def _authorizer(action: int, arg1: str | None, arg2: str | None, db: str | None, src: str | None) -> int:
    if action in _ALLOWED_ACTIONS:
        if action == sqlite3.SQLITE_READ and arg1 and arg1.lower().startswith("sqlite_"):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


_Authorizer = Callable[[int, str | None, str | None, str | None, str | None], int]


def _scoped_authorizer(auth: AuthContext) -> _Authorizer:
    """Authorizer that also enforces the RBAC allow-list at the database level.

    The validator is the primary gate; this is defense in depth so that a
    validator bug cannot read a forbidden table or a denied column.
    """
    allowed = {t.lower() for t in auth.allowed_tables}
    denied = {c.lower() for c in auth.denied_columns}

    def check(action: int, arg1: str | None, arg2: str | None, db: str | None, src: str | None) -> int:
        verdict = _authorizer(action, arg1, arg2, db, src)
        if verdict != sqlite3.SQLITE_OK or action != sqlite3.SQLITE_READ or not arg1:
            return verdict
        table = arg1.lower()
        if table not in allowed:
            return sqlite3.SQLITE_DENY
        if arg2 and f"{table}.{arg2.lower()}" in denied:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    return check


_PII_SAMPLE_KEYWORDS = frozenset(
    {
        "tax_number",
        "vergi_no",
        "tckn",
        "tc_kimlik",
        "telefon",
        "eposta",
        "email",
        "iban",
        "password",
        "parola",
        "sifre",
        "credit_card",
        "maas",
        "brut_maas",
        "net_maas",
        "prim",
    }
)


def _is_pii_sample_col(col_name: str) -> bool:
    low = col_name.lower()
    return low in _PII_SAMPLE_KEYWORDS or any(kw in low for kw in _PII_SAMPLE_KEYWORDS)


class SQLiteAdapter:
    """Read-only SQLite access with layered protection:

    1. file opened with ``mode=ro`` (URI),
    2. ``PRAGMA query_only = ON``,
    3. an authorizer that allows only SELECT/READ/FUNCTION and, when the query
       carries an identity, only the tables/columns that identity may read,
    4. a progress-handler timeout, a per-value size limit and a hard row cap.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        if not self._path.exists():
            raise ExecutionError(f"veritabanı bulunamadı: {self._path.name}")

    @property
    def dialect(self) -> Dialect:
        return Dialect.SQLITE

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(f"{self._path.resolve().as_uri()}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = ON")
        return conn

    def introspect(self) -> SchemaSnapshot:
        conn = self._connect()
        try:
            names = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )]  # fmt: skip
            cols_by_table: list[tuple[str, str, tuple[ColumnInfo, ...]]] = []
            pk_by_table: dict[str, str] = {}
            for name in names:
                quoted = '"' + name.replace('"', '""') + '"'
                cols = tuple(
                    ColumnInfo(name=r[1], data_type=r[2] or "", nullable=not r[3], is_primary_key=bool(r[5]))
                    for r in conn.execute(f"PRAGMA table_info({quoted})")
                )
                cols_by_table.append((name, quoted, cols))
                pk_col = next((c.name for c in cols if c.is_primary_key), None)
                if pk_col is not None:
                    pk_by_table[name] = pk_col
                    pk_by_table[name.casefold()] = pk_col

            tables: list[TableInfo] = []
            for name, quoted, cols in cols_by_table:
                fks: list[ForeignKey] = []
                for r in conn.execute(f"PRAGMA foreign_key_list({quoted})"):
                    ref_table = str(r[2]) if r[2] is not None else ""
                    from_col = str(r[3]) if r[3] is not None else ""
                    ref_col = (
                        str(r[4])
                        if r[4] is not None
                        else (pk_by_table.get(ref_table) or pk_by_table.get(ref_table.casefold()) or "")
                    )
                    if from_col and ref_table and ref_col:
                        fks.append(ForeignKey(column=from_col, ref_table=ref_table, ref_column=ref_col))
                tables.append(TableInfo(name=name, columns=cols, foreign_keys=tuple(fks)))
            return SchemaSnapshot(dialect=Dialect.SQLITE, tables=tuple(tables))
        finally:
            conn.close()

    def execute(self, query: ApprovedQuery) -> ExecutionResult:
        conn = self._connect()
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, _MAX_VALUE_BYTES)
        conn.set_authorizer(_scoped_authorizer(query.auth) if query.auth is not None else _authorizer)
        deadline = time.monotonic() + query.timeout_ms / 1000
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
        started = time.perf_counter()
        try:
            cur = conn.execute(query.sql)
            rows = cur.fetchmany(query.max_rows + 1)
            columns = tuple(d[0] for d in cur.description or ())
            truncated = len(rows) > query.max_rows
            if not truncated and len(rows) == query.max_rows and query.probe_sql:
                try:
                    probe_rows = conn.execute(query.probe_sql).fetchmany(query.max_rows + 1)
                    truncated = len(probe_rows) > query.max_rows
                except sqlite3.Error:
                    truncated = False
        except sqlite3.Error as exc:
            raise ExecutionError("sorgu yürütülemedi") from exc
        finally:
            conn.close()
        return ExecutionResult(
            columns=columns,
            rows=tuple(tuple(r) for r in rows[: query.max_rows]),
            truncated=truncated,
            elapsed_ms=(time.perf_counter() - started) * 1000,
        )

    def explain(self, query: ApprovedQuery) -> str:
        """Return non-executing ``EXPLAIN QUERY PLAN`` output for an approved SELECT query."""
        if query.dialect is not Dialect.SQLITE:
            raise ExecutionError("Sorgu diyalekti SQLite değil")
        conn = self._connect()
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, _MAX_VALUE_BYTES)
        conn.set_authorizer(_scoped_authorizer(query.auth) if query.auth is not None else _authorizer)
        deadline = time.monotonic() + query.timeout_ms / 1000
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
        try:
            cur = conn.execute(f"EXPLAIN QUERY PLAN {query.sql}")
            rows = cur.fetchall()
        except sqlite3.Error as exc:
            raise ExecutionError("EXPLAIN planı oluşturulamadı") from exc
        finally:
            conn.close()
        if not rows:
            return "(boş EXPLAIN planı)"
        return "\n".join(" | ".join(str(col) for col in row) for row in rows)

    def sample_values(
        self,
        schema: SchemaSnapshot | None = None,
        *,
        max_per_column: int = 3,
    ) -> dict[str, tuple[object, ...]]:
        """Collect up to ``max_per_column`` distinct non-PII categorical samples per column."""
        if max_per_column <= 0:
            return {}
        target_schema = schema if schema is not None else self.introspect()
        conn = self._connect()
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, _MAX_VALUE_BYTES)
        conn.set_authorizer(_authorizer)
        samples: dict[str, tuple[object, ...]] = {}
        try:
            for table in target_schema.tables:
                q_table = '"' + table.name.replace('"', '""') + '"'
                for col in table.columns:
                    if col.is_primary_key or _is_pii_sample_col(col.name):
                        continue
                    dtype = col.data_type.upper()
                    is_text = any(tok in dtype for tok in ("TEXT", "CHAR", "CLOB", "STR"))
                    is_flag = col.name.lower() in {"aktif", "is_active"}
                    if not (is_text or is_flag):
                        continue
                    # Skip likely date/timestamp or free-form long text identifiers by name heuristic
                    if any(
                        skip in col.name.lower() for skip in ("tarih", "_dt", "_date", "aciklama", "takip_no")
                    ):
                        continue
                    q_col = '"' + col.name.replace('"', '""') + '"'
                    try:
                        # Only surface low-cardinality categorical/enum columns (<= 25 distinct values)
                        # so wide tables are not bloated by arbitrary IDs, URLs, or free-text samples.
                        probe = conn.execute(
                            f"SELECT DISTINCT {q_col} FROM {q_table} WHERE {q_col} IS NOT NULL LIMIT 26",
                        ).fetchall()
                    except sqlite3.Error:
                        continue
                    if len(probe) > 25:
                        continue
                    vals = tuple(
                        r[0]
                        for r in probe[:max_per_column]
                        if r[0] is not None and str(r[0]).strip() and len(str(r[0]).strip()) <= 32
                    )
                    if vals:
                        samples[f"{table.name}.{col.name}"] = vals
        finally:
            conn.close()
        return samples
