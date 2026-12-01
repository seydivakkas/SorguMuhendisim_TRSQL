"""Tests for V2/F1.09 tenant-isolated schema cache and atomic diff invalidation."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.orchestration import CacheKey, TenantSchemaCache
from backend.schema_intelligence import diff_snapshots


def _snap(tenant_id: str, cols: tuple[ColumnInfo, ...]) -> SchemaSnapshotV2:
    tbl = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=cols,
    )
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id=tenant_id,
        dialect=Dialect.POSTGRES,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (tbl,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f1_09_01_schema_diff_invalidates_stale_cache_atomically() -> None:
    """V2-T-F1.09-01: Applying a schema diff purges stale schema cache entries cleanly."""
    c1 = (
        ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
        ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
    )
    c2 = (*c1, ColumnInfo(name="discount", data_type="DECIMAL(12,2)", nullable=True))

    snap_v1 = _snap("tenant-a", c1)
    snap_v2 = _snap("tenant-a", c2)
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-a",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped_v1 = scope_schema_v2(snap_v1, auth)
    key_v1 = CacheKey(
        tenant_id="tenant-a",
        connection_id="conn-erp",
        schema_hash=scoped_v1.schema_hash,
        policy_hash=scoped_v1.policy_hash,
        scope_hash=scoped_v1.scope_hash,
        model_version="hati-v2",
    )

    cache = TenantSchemaCache()
    cache.put(key_v1, "SELECT SUM(amount) FROM sales.orders")
    assert cache.get(key_v1) is not None

    diff = diff_snapshots(snap_v1, snap_v2)
    removed = cache.invalidate_on_diff(tenant_id="tenant-a", connection_id="conn-erp", diff=diff)
    assert removed == 1
    assert cache.get(key_v1) is None


def test_v2_t_f1_09_02_cross_tenant_cache_keys_never_collide_or_hit() -> None:
    """V2-T-F1.09-02: Tenant B never receives a cache hit for Tenant A's schema/plan."""
    cols = (ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),)
    snap_a = _snap("tenant-a", cols)
    snap_b = _snap("tenant-b", cols)

    auth_a = AuthContext(
        user_id="u-a",
        tenant_id="tenant-a",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    auth_b = AuthContext(
        user_id="u-b",
        tenant_id="tenant-b",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped_a = scope_schema_v2(snap_a, auth_a)
    scoped_b = scope_schema_v2(snap_b, auth_b)

    key_a = CacheKey(
        tenant_id="tenant-a",
        connection_id="conn-erp",
        schema_hash=scoped_a.schema_hash,
        policy_hash=scoped_a.policy_hash,
        scope_hash=scoped_a.scope_hash,
        model_version="hati-v2",
    )
    key_b = CacheKey(
        tenant_id="tenant-b",
        connection_id="conn-erp",
        schema_hash=scoped_b.schema_hash,
        policy_hash=scoped_b.policy_hash,
        scope_hash=scoped_b.scope_hash,
        model_version="hati-v2",
    )

    cache = TenantSchemaCache()
    cache.put(key_a, "SELECT COUNT(*) FROM sales.orders")
    assert cache.get(key_a) is not None
    assert cache.get(key_b) is None
