"""Dialect-specific database adapters behind the ``DatabaseAdapter`` port.

This is the **only** module allowed to import database drivers
(``sqlite3``, ``psycopg``, ``sqlalchemy``...). Only ``execution_engine``
(and connection registration in ``orchestration``) may use it.
"""

from backend.database_adapters.capability_matrix import (
    DEFAULT_DIALECT_CAPABILITY_MATRIX,
    ApprovalDecision,
    DialectCapabilityMatrix,
    DialectCapabilityRow,
    RuntimeAdapterRegistry,
)
from backend.database_adapters.health import ConnectionHealth, probe_connection_health
from backend.database_adapters.import_workspace import (
    ImportManifest,
    ImportSecurityError,
    import_csv_to_workspace,
)
from backend.database_adapters.introspection import (
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    UniqueConstraintSpec,
    capture_schema_snapshot_v2,
    compute_schema_hash_v2,
)
from backend.database_adapters.pooling import PooledConnection, PoolLease, TenantConnectionPool
from backend.database_adapters.postgres import PostgresAdapter
from backend.database_adapters.sqlite import SQLiteAdapter

__all__ = [
    "DEFAULT_DIALECT_CAPABILITY_MATRIX",
    "ApprovalDecision",
    "ConnectionHealth",
    "DialectCapabilityMatrix",
    "DialectCapabilityRow",
    "GroupedForeignKey",
    "ImportManifest",
    "ImportSecurityError",
    "PoolLease",
    "PooledConnection",
    "PostgresAdapter",
    "QualifiedTable",
    "RuntimeAdapterRegistry",
    "SQLiteAdapter",
    "SchemaSnapshotV2",
    "TenantConnectionPool",
    "UniqueConstraintSpec",
    "capture_schema_snapshot_v2",
    "compute_schema_hash_v2",
    "import_csv_to_workspace",
    "probe_connection_health",
]
