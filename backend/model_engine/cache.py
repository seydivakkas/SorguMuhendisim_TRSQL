"""Tenant- and scope-isolated prefix/KV inference cache with TTL (V2/F5.07)."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import Field

from backend.core.contracts import Contract


class InferenceCacheKey(Contract):
    """Scoped cache key preventing cross-tenant, cross-role, or cross-model reuse."""

    tenant_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_sha: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_prefix_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @property
    def digest(self) -> str:
        raw = f"{self.tenant_id}:{self.scope_hash}:{self.model_sha}:{self.prompt_prefix_hash}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def hash_prompt_prefix(prefix: str) -> str:
    """Compute canonical SHA-256 of a prompt prefix."""
    return hashlib.sha256(prefix.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class _CacheEntry:
    value: str
    expires_at: float


class PrefixKvCache:
    """In-memory prefix/KV cache keyed by ``InferenceCacheKey``; disabled when unsupported."""

    def __init__(
        self,
        *,
        backend_supported: bool = True,
        ttl_seconds: float = 300.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if ttl_seconds <= 0.0:
            raise ValueError("ttl_seconds pozitif olmalıdır.")
        self._supported = backend_supported
        self._ttl = ttl_seconds
        self._clock = clock or time.monotonic
        self._entries: dict[str, _CacheEntry] = {}

    @property
    def enabled(self) -> bool:
        return self._supported

    def get(self, key: InferenceCacheKey) -> str | None:
        if not self._supported:
            return None
        digest = key.digest
        entry = self._entries.get(digest)
        if entry is None:
            return None
        if self._clock() >= entry.expires_at:
            del self._entries[digest]
            return None
        return entry.value

    def put(self, key: InferenceCacheKey, value: str) -> bool:
        if not self._supported:
            return False
        self._entries[key.digest] = _CacheEntry(value=value, expires_at=self._clock() + self._ttl)
        return True


__all__ = ["InferenceCacheKey", "PrefixKvCache", "hash_prompt_prefix"]
