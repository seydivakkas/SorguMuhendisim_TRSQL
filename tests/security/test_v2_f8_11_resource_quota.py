"""Security tests for V2/F8.11 per-tenant ResourceQuota enforcement."""

from __future__ import annotations

import pytest

from backend.api import (
    ConcurrencyLimitExceededError,
    RateLimitExceededError,
    RequestTooLargeError,
    TokenBucketQuotaLimiter,
)
from backend.core import ResourceQuota
from backend.policy_engine import DbCostQuotaError, enforce_db_cost_quota

pytestmark = pytest.mark.security


def test_v2_t_f8_11_01_burst_concurrency_and_payload_limits_enforced() -> None:
    """V2-T-F8.11-01: Token burst, concurrent request limit, and payload cap are enforced."""
    now = 100.0
    limiter = TokenBucketQuotaLimiter(clock=lambda: now)
    quota = ResourceQuota(
        tokens_per_minute=60,
        burst_capacity=2,
        max_concurrent=1,
        max_db_cost=500.0,
        max_payload_bytes=512,
    )

    with pytest.raises(RequestTooLargeError):
        limiter.acquire("tenant-a", quota, payload_bytes=1024)

    lease = limiter.acquire("tenant-a", quota, payload_bytes=128)
    assert lease.active_concurrent == 1

    with pytest.raises(ConcurrencyLimitExceededError):
        limiter.acquire("tenant-a", quota, payload_bytes=128)

    limiter.release("tenant-a")
    limiter.acquire("tenant-a", quota, payload_bytes=128)
    limiter.release("tenant-a")

    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.acquire("tenant-a", quota, payload_bytes=128)
    assert exc_info.value.retry_after_seconds >= 1

    now += 2.0
    refilled = limiter.acquire("tenant-a", quota, payload_bytes=128)
    assert refilled.remaining_tokens >= 0.0


def test_v2_t_f8_11_02_db_cost_quota_blocks_expensive_plans_and_isolates_tenants() -> None:
    """V2-T-F8.11-02: Excessive DB cost raises DbCostQuotaError; other tenants stay unaffected."""
    quota = ResourceQuota(
        tokens_per_minute=30,
        burst_capacity=2,
        max_concurrent=2,
        max_db_cost=250.0,
        max_payload_bytes=1024,
    )

    with pytest.raises(DbCostQuotaError):
        enforce_db_cost_quota(250.5, quota, requested_row_cap=100, max_rows_ceiling=1000)

    bounded = enforce_db_cost_quota(120.0, quota, requested_row_cap=2000, max_rows_ceiling=500)
    assert bounded == 500

    limiter = TokenBucketQuotaLimiter(clock=lambda: 50.0)
    limiter.acquire("tenant-noisy", quota)
    limiter.acquire("tenant-noisy", quota)
    with pytest.raises(ConcurrencyLimitExceededError):
        limiter.acquire("tenant-noisy", quota)

    quiet_lease = limiter.acquire("tenant-quiet", quota)
    assert quiet_lease.active_concurrent == 1
