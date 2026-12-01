"""Tests for V2/F6.05 — Tenant/connection/role pool reuse reset and discard."""

from __future__ import annotations

import pytest

from backend.database_adapters import TenantConnectionPool


class _FakePooledConn:
    def __init__(self, fail_reset: bool = False) -> None:
        self.rls_calls: list[tuple[str, str]] = []
        self.reset_calls = 0
        self.closed = False
        self.fail_reset = fail_reset

    def apply_rls_context(self, tenant_id: str, user_id: str) -> None:
        self.rls_calls.append((tenant_id, user_id))

    def reset_and_rollback(self) -> None:
        self.reset_calls += 1
        if self.fail_reset:
            raise RuntimeError("rollback failed")

    def close(self) -> None:
        self.closed = True


def test_v2_f6_05_pool_isolates_keys_and_resets_context_on_reuse() -> None:
    """V2-T-F6.05-01: Pool keys isolate tenants and reset/re-apply RLS on reuse."""
    created: list[_FakePooledConn] = []

    def _factory(_t: str, _c: str, _r: str) -> _FakePooledConn:
        conn = _FakePooledConn()
        created.append(conn)
        return conn

    pool = TenantConnectionPool(_factory, max_per_key=2)

    with pool.acquire(tenant_id="t-a", connection_id="erp", db_role="reader", user_id="u-1") as (
        lease1,
        conn1,
    ):
        assert lease1.reused is False
        assert conn1.rls_calls == [("t-a", "u-1")]

    assert conn1.reset_calls == 1

    # Different tenant gets a separate physical connection, never reusing t-a's connection
    with pool.acquire(tenant_id="t-b", connection_id="erp", db_role="reader", user_id="u-2") as (
        lease_b,
        conn_b,
    ):
        assert lease_b.reused is False
        assert conn_b is not conn1

    # Same (t-a, erp, reader) key reuses conn1 and re-applies new user RLS context
    with pool.acquire(tenant_id="t-a", connection_id="erp", db_role="reader", user_id="u-9") as (
        lease2,
        conn2,
    ):
        assert lease2.reused is True
        assert conn2 is conn1
        assert conn2.rls_calls[-1] == ("t-a", "u-9")


def test_v2_f6_05_rollback_failure_discards_and_closes_connection() -> None:
    """V2-T-F6.05-02: Rollback error discards and closes connection instead of returning it to pool."""
    bad_conn = _FakePooledConn(fail_reset=True)
    pool = TenantConnectionPool(lambda _t, _c, _r: bad_conn, max_per_key=2)

    with pool.acquire(tenant_id="t-a", connection_id="erp", db_role="reader", user_id="u-1"):
        pass

    assert bad_conn.closed is True
    assert pool.discarded_count == 1
    assert pool.idle_count("t-a", "erp", "reader") == 0

    # Exception inside user block also discards connection
    good_conn = _FakePooledConn(fail_reset=False)
    pool2 = TenantConnectionPool(lambda _t, _c, _r: good_conn, max_per_key=2)
    with (
        pytest.raises(ValueError, match="boom"),
        pool2.acquire(tenant_id="t-a", connection_id="erp", db_role="reader", user_id="u-1"),
    ):
        raise ValueError("boom")

    assert good_conn.closed is True
    assert pool2.discarded_count == 1
