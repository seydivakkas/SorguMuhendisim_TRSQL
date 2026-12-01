"""Read-only, RBAC, timeout, SQL dialect, and license decision matrix for database adapters (V2/F6.12)."""

from __future__ import annotations

from typing import Literal

from backend.core import AuthorizationError, Contract, Dialect

ApprovalDecision = Literal["APPROVED", "DEFERRED", "REJECTED"]


class DialectCapabilityRow(Contract):
    """Evidenced security, capability, and license evaluation for one database engine."""

    dialect_name: str
    driver_package: str
    license_name: str
    supports_readonly_role: bool
    supports_rls_or_rbac: bool
    supports_statement_timeout: bool
    supports_sqlglot_ast: bool
    approval_decision: ApprovalDecision
    approved_for_runtime: bool
    rationale: str


class DialectCapabilityMatrix(Contract):
    """Controlled evaluation table governing which database adapters may enter runtime."""

    rows: tuple[DialectCapabilityRow, ...]

    def get(self, dialect_name: str) -> DialectCapabilityRow | None:
        key = dialect_name.strip().lower()
        return next((r for r in self.rows if r.dialect_name.lower() == key), None)

    def assert_approved_for_runtime(self, dialect_name: str) -> DialectCapabilityRow:
        """Fail closed unless ``dialect_name`` is explicitly approved for runtime."""
        row = self.get(dialect_name)
        if row is None or not row.approved_for_runtime or row.approval_decision != "APPROVED":
            raise AuthorizationError(
                f"'{dialect_name}' veritabanı lehçesi/adaptörü çalışma zamanı için onaylı değildir."
            )
        return row


DEFAULT_DIALECT_CAPABILITY_MATRIX = DialectCapabilityMatrix(
    rows=(
        DialectCapabilityRow(
            dialect_name=Dialect.POSTGRES.value,
            driver_package="psycopg",
            license_name="LGPL-3.0",
            supports_readonly_role=True,
            supports_rls_or_rbac=True,
            supports_statement_timeout=True,
            supports_sqlglot_ast=True,
            approval_decision="APPROVED",
            approved_for_runtime=True,
            rationale=(
                "Tam salt-okunur rol, RLS oturum bağlamı, statement_timeout "
                "ve SQLGlot AST doğrulaması mevcut."
            ),
        ),
        DialectCapabilityRow(
            dialect_name=Dialect.SQLITE.value,
            driver_package="sqlite3 (stdlib)",
            license_name="PSF / Public Domain",
            supports_readonly_role=True,
            supports_rls_or_rbac=False,
            supports_statement_timeout=True,
            supports_sqlglot_ast=True,
            approval_decision="APPROVED",
            approved_for_runtime=True,
            rationale=(
                "Yalnız yerel test/benchmark için authorizer, "
                "PRAGMA query_only ve progress handler ile onaylı."
            ),
        ),
        DialectCapabilityRow(
            dialect_name="mysql",
            driver_package="pymysql / mysql-connector",
            license_name="MIT / GPLv2",
            supports_readonly_role=True,
            supports_rls_or_rbac=False,
            supports_statement_timeout=True,
            supports_sqlglot_ast=True,
            approval_decision="DEFERRED",
            approved_for_runtime=False,
            rationale=(
                "Native RLS yokluğu ve lisans/sürücü izolasyonu ADR onayı "
                "beklediği için runtime dışı bırakıldı."
            ),
        ),
        DialectCapabilityRow(
            dialect_name="duckdb",
            driver_package="duckdb",
            license_name="MIT",
            supports_readonly_role=False,
            supports_rls_or_rbac=False,
            supports_statement_timeout=False,
            supports_sqlglot_ast=True,
            approval_decision="DEFERRED",
            approved_for_runtime=False,
            rationale="Satır düzeyi RBAC, merkezi bağlantı rol izolasyonu ve timeout güvencesi yetersiz.",
        ),
        DialectCapabilityRow(
            dialect_name="mssql",
            driver_package="pyodbc / mssql-python",
            license_name="MIT + ODBC OS bağımlılığı",
            supports_readonly_role=True,
            supports_rls_or_rbac=True,
            supports_statement_timeout=True,
            supports_sqlglot_ast=True,
            approval_decision="DEFERRED",
            approved_for_runtime=False,
            rationale="Offline-first on-prem ODBC sürücü paketleme ve ADR-0001 sınır onayı henüz verilmedi.",
        ),
    )
)


class RuntimeAdapterRegistry:
    """Registry that refuses registration or lookup of unapproved dialect adapters."""

    def __init__(self, matrix: DialectCapabilityMatrix = DEFAULT_DIALECT_CAPABILITY_MATRIX) -> None:
        self._matrix = matrix
        self._factories: dict[str, object] = {}

    def register(self, dialect_name: str, adapter_factory: object) -> None:
        self._matrix.assert_approved_for_runtime(dialect_name)
        self._factories[dialect_name.strip().lower()] = adapter_factory

    def resolve(self, dialect_name: str) -> object:
        self._matrix.assert_approved_for_runtime(dialect_name)
        key = dialect_name.strip().lower()
        if key not in self._factories:
            raise KeyError(f"'{dialect_name}' için kayıtlı adaptör bulunamadı.")
        return self._factories[key]


__all__ = [
    "DEFAULT_DIALECT_CAPABILITY_MATRIX",
    "ApprovalDecision",
    "DialectCapabilityMatrix",
    "DialectCapabilityRow",
    "RuntimeAdapterRegistry",
]
