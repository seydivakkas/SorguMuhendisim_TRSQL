"""Tests for V2/F1.02 scoped column description embedding cache."""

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
from backend.rag import DeterministicHashEmbedder
from backend.schema_linking import ColumnEmbeddingCache


class _CountingEmbedder:
    def __init__(self) -> None:
        self._inner = DeterministicHashEmbedder(dim=16)
        self.calls = 0
        self.texts_embedded = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        self.texts_embedded += len(texts)
        return self._inner.embed(texts)


def _snapshot() -> SchemaSnapshotV2:
    tbl = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(tbl,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (tbl,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f1_02_01_same_snapshot_and_description_hits_cache() -> None:
    """V2-T-F1.02-01: Identical scope_hash, model_sha, and description hits cache with 0 misses."""
    snap = _snapshot()
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped = scope_schema_v2(snap, auth)
    descs = {"sales.orders.amount": "Net sipariş tutarı"}
    embedder = _CountingEmbedder()
    cache = ColumnEmbeddingCache()

    v1, s1 = cache.get_or_compute(scoped, model_sha="sha-v1", descriptions=descs, embedder=embedder)
    assert s1.hits == 0
    assert s1.misses == 2
    assert embedder.calls == 1

    v2, s2 = cache.get_or_compute(scoped, model_sha="sha-v1", descriptions=descs, embedder=embedder)
    assert s2.hits == 2
    assert s2.misses == 0
    assert embedder.calls == 1
    assert v1 == v2


def test_v2_t_f1_02_02_description_or_scope_change_invalidates_stale_vector() -> None:
    """V2-T-F1.02-02: Modifying approved description or scope_hash forces recomputation."""
    snap = _snapshot()
    auth_a = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    auth_b = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst", "reviewer"),
        allowed_tables=("sales.orders",),
    )
    scoped_a = scope_schema_v2(snap, auth_a)
    scoped_b = scope_schema_v2(snap, auth_b)
    embedder = _CountingEmbedder()
    cache = ColumnEmbeddingCache()

    v1, _ = cache.get_or_compute(
        scoped_a,
        model_sha="sha-v1",
        descriptions={"sales.orders.amount": "Eski tanım"},
        embedder=embedder,
    )
    v2, stats_desc = cache.get_or_compute(
        scoped_a,
        model_sha="sha-v1",
        descriptions={"sales.orders.amount": "KDV hariç net satış tutarı"},
        embedder=embedder,
    )
    assert stats_desc.misses == 1
    assert stats_desc.hits == 1
    assert v1[("sales.orders", "amount")] != v2[("sales.orders", "amount")]

    _, stats_scope = cache.get_or_compute(
        scoped_b,
        model_sha="sha-v1",
        descriptions={"sales.orders.amount": "KDV hariç net satış tutarı"},
        embedder=embedder,
    )
    assert stats_scope.misses == 2
    assert stats_scope.hits == 0
