"""Tests for V2/F5.07 — Scoped prefix/KV cache and cross-tenant isolation."""

from __future__ import annotations

from backend.model_engine import InferenceCacheKey, PrefixKvCache, hash_prompt_prefix


def test_v2_f5_07_same_scope_hits_cache_and_ttl_expires() -> None:
    """V2-T-F5.07-01: Identical tenant/scope/model/prefix hits cache until TTL expires."""
    now = [100.0]
    cache = PrefixKvCache(backend_supported=True, ttl_seconds=60.0, clock=lambda: now[0])
    key = InferenceCacheKey(
        tenant_id="t-demo",
        scope_hash="a" * 64,
        model_sha="b" * 64,
        prompt_prefix_hash=hash_prompt_prefix("M-Schema dealers(id, name)"),
    )

    assert cache.put(key, "cached-kv-handle") is True
    assert cache.get(key) == "cached-kv-handle"

    now[0] += 61.0
    assert cache.get(key) is None

    disabled = PrefixKvCache(backend_supported=False)
    assert disabled.put(key, "val") is False
    assert disabled.get(key) is None


def test_v2_f5_07_prevents_cross_tenant_or_cross_role_prefix_reuse() -> None:
    """V2-T-F5.07-02: Different tenant or role scope never reuses cached prefix."""
    cache = PrefixKvCache(backend_supported=True)
    prefix = hash_prompt_prefix("M-Schema sales(id, total)")
    key_a = InferenceCacheKey(
        tenant_id="t-a",
        scope_hash="a" * 64,
        model_sha="b" * 64,
        prompt_prefix_hash=prefix,
    )
    key_b = InferenceCacheKey(
        tenant_id="t-b",
        scope_hash="a" * 64,
        model_sha="b" * 64,
        prompt_prefix_hash=prefix,
    )
    key_diff_role = InferenceCacheKey(
        tenant_id="t-a",
        scope_hash="c" * 64,
        model_sha="b" * 64,
        prompt_prefix_hash=prefix,
    )

    cache.put(key_a, "tenant-a-kv")
    assert cache.get(key_b) is None
    assert cache.get(key_diff_role) is None
