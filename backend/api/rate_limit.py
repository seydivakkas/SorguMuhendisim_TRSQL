"""L1 rate limiting, request size validation, and tenant/connection ownership checks."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

from backend.core.config import AuthSettings
from backend.core.contracts import AuthContext, ResourceQuota
from backend.core.errors import AuthorizationError, TRSQLError


class RateLimitExceededError(TRSQLError):
    """Raised when a user/tenant exceeds their sliding-window or token-bucket quota."""

    def __init__(self, retry_after_seconds: int = 60) -> None:
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__("İstek limiti aşıldı; lütfen daha sonra tekrar deneyin.")


class ConcurrencyLimitExceededError(TRSQLError):
    """Raised when a tenant exceeds its concurrent request quota."""


class RequestTooLargeError(TRSQLError):
    """Raised when an incoming request payload or question exceeds size bounds."""


class RateLimiter:
    """Thread-safe sliding-window rate limiter keyed by ``tenant_id:user_id``."""

    def __init__(
        self,
        settings: AuthSettings | None = None,
        *,
        limit_per_minute: int | None = None,
        window_seconds: float = 60.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        effective = (
            limit_per_minute
            if limit_per_minute is not None
            else (settings or AuthSettings()).rate_limit_per_minute
        )
        if effective <= 0:
            raise ValueError("limit_per_minute must be positive")
        if window_seconds <= 0.0:
            raise ValueError("window_seconds must be positive")
        self._limit = effective
        self._window = window_seconds
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    @property
    def limit_per_minute(self) -> int:
        return self._limit

    @staticmethod
    def key_for(auth: AuthContext) -> str:
        return f"{auth.tenant_id}:{auth.user_id}"

    def check(self, key: str) -> tuple[bool, int]:
        """Check and consume one slot for ``key``.

        Returns ``(allowed, value)`` where ``value`` is remaining quota when
        ``allowed=True`` or ``retry_after_seconds`` when ``allowed=False``.
        """
        now = self._clock()
        cutoff = now - self._window
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._limit:
                oldest = bucket[0]
                retry_after = max(1, math.ceil((oldest + self._window) - now))
                return False, retry_after
            bucket.append(now)
            return True, self._limit - len(bucket)

    def retry_after(self, key: str) -> int | None:
        """Return seconds until ``key`` may proceed, or ``None`` if it is under quota.

        Unlike :meth:`check`, this does not consume a slot.
        """
        now = self._clock()
        cutoff = now - self._window
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return None
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del self._buckets[key]
                return None
            if len(bucket) < self._limit:
                return None
            return max(1, math.ceil((bucket[0] + self._window) - now))

    def check_auth(self, auth: AuthContext) -> tuple[bool, int]:
        """Apply sliding-window rate limiting per ``(tenant_id, user_id)``."""
        return self.check(self.key_for(auth))

    def enforce(self, auth: AuthContext) -> int:
        """Consume one request slot or raise :class:`RateLimitExceededError`."""
        allowed, value = self.check_auth(auth)
        if not allowed:
            raise RateLimitExceededError(retry_after_seconds=value)
        return value


def validate_request_size(
    question: str,
    *,
    max_question_chars: int = 2000,
    max_payload_bytes: int = 16_384,
    payload_bytes: int | None = None,
) -> None:
    """Validate incoming request byte size and question length."""
    if payload_bytes is not None and payload_bytes > max_payload_bytes:
        raise RequestTooLargeError("İstek boyutu izin verilen sınırı aşıyor.")
    stripped = question.strip()
    if not stripped:
        raise ValueError("Soru metni boş olamaz.")
    if len(question) > max_question_chars:
        raise RequestTooLargeError("Soru uzunluğu izin verilen sınırı aşıyor.")


def check_connection_ownership(
    connection_id: str,
    auth: AuthContext,
    connection_owners: Mapping[str, str | Collection[str]] | None,
    *,
    fail_closed: bool = False,
) -> None:
    """Ensure ``auth.tenant_id`` owns or is authorized for ``connection_id``.

    When ``connection_owners`` is ``None`` and ``fail_closed`` is ``False``,
    ownership checks are treated as unconfigured (explicit dev/test mode).
    In production or when ``fail_closed=True``, missing ownership rejects.
    """
    if connection_owners is None:
        if fail_closed:
            raise AuthorizationError("Bağlantı sahiplik haritası yapılandırılmamış; erişim reddedildi.")
        return
    owner = connection_owners.get(connection_id)
    if owner is None:
        raise AuthorizationError("Bu veritabanı bağlantısına erişim yetkiniz yok.")
    if isinstance(owner, str):
        if owner != auth.tenant_id:
            raise AuthorizationError("Bu veritabanı bağlantısına erişim yetkiniz yok.")
        return
    if auth.tenant_id not in owner:
        raise AuthorizationError("Bu veritabanı bağlantısına erişim yetkiniz yok.")


@dataclass(frozen=True, slots=True)
class QuotaLease:
    """Active concurrency lease returned by :class:`TokenBucketQuotaLimiter`."""

    tenant_id: str
    remaining_tokens: float
    active_concurrent: int


class TokenBucketQuotaLimiter:
    """Thread-safe per-tenant token-bucket, payload, and concurrency limiter (V2/F8.11)."""

    def __init__(self, *, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._tokens: dict[str, tuple[float, float]] = {}
        self._active: dict[str, int] = {}

    def acquire(
        self,
        tenant_id: str,
        quota: ResourceQuota,
        *,
        payload_bytes: int | None = None,
        cost: float = 1.0,
    ) -> QuotaLease:
        """Consume ``cost`` tokens and reserve one concurrent slot or fail closed."""
        if cost <= 0:
            raise ValueError("cost must be positive")
        if payload_bytes is not None and payload_bytes > quota.max_payload_bytes:
            raise RequestTooLargeError("İstek boyutu kiracı kota sınırını aşıyor.")

        now = self._clock()
        refill_per_sec = quota.tokens_per_minute / 60.0
        capacity = float(quota.burst_capacity)

        with self._lock:
            active_now = self._active.get(tenant_id, 0)
            if active_now >= quota.max_concurrent:
                raise ConcurrencyLimitExceededError(
                    f"Eşzamanlı istek sınırı ({quota.max_concurrent}) aşıldı."
                )

            tokens, last_ts = self._tokens.get(tenant_id, (capacity, now))
            elapsed = max(0.0, now - last_ts)
            tokens = min(capacity, tokens + elapsed * refill_per_sec)

            if tokens < cost:
                deficit = cost - tokens
                retry_after = max(1, math.ceil(deficit / refill_per_sec)) if refill_per_sec > 0 else 60
                self._tokens[tenant_id] = (tokens, now)
                raise RateLimitExceededError(retry_after_seconds=retry_after)

            new_tokens = tokens - cost
            new_active = active_now + 1
            self._tokens[tenant_id] = (new_tokens, now)
            self._active[tenant_id] = new_active
            return QuotaLease(
                tenant_id=tenant_id,
                remaining_tokens=new_tokens,
                active_concurrent=new_active,
            )

    def release(self, tenant_id: str) -> None:
        """Release one concurrent request slot for ``tenant_id``."""
        with self._lock:
            current = self._active.get(tenant_id, 0)
            if current <= 1:
                self._active.pop(tenant_id, None)
            else:
                self._active[tenant_id] = current - 1
