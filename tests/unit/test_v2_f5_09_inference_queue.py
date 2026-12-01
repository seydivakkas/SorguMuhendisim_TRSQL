"""Tests for V2/F5.09 — Bounded inference queue, fairness, backpressure, and isolation."""

from __future__ import annotations

import pytest

from backend.core.contracts import AuthContext
from backend.core.errors import AuthorizationError
from backend.orchestration import BoundedInferenceQueue, JobStatus, QueueFullError


def _auth(tenant_id: str, user_id: str) -> AuthContext:
    return AuthContext(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"dealers"}),
        max_rows=100,
    )


def test_v2_f5_09_preserves_fifo_per_tenant_and_fair_round_robin() -> None:
    """V2-T-F5.09-01: Per-tenant FIFO order and cross-tenant round-robin fairness are preserved."""
    queue = BoundedInferenceQueue(max_size=10, max_per_tenant=4)
    a = _auth("t-a", "u-1")
    b = _auth("t-b", "u-2")

    ja1 = queue.enqueue(a, profile_id="xiyansql-fast")
    ja2 = queue.enqueue(a, profile_id="hati-enterprise")
    jb1 = queue.enqueue(b, profile_id="xiyansql-fast")

    d1 = queue.dequeue()
    d2 = queue.dequeue()
    d3 = queue.dequeue()
    assert d1 is not None and d1.job_id == ja1.job_id
    assert d2 is not None and d2.job_id == jb1.job_id
    assert d3 is not None and d3.job_id == ja2.job_id
    assert d1.status is JobStatus.RUNNING
    assert queue.dequeue() is None


def test_v2_f5_09_full_queue_raises_backpressure_and_blocks_cross_tenant_read() -> None:
    """V2-T-F5.09-02: Full queue triggers QueueFullError; wrong tenant cannot read job."""
    queue = BoundedInferenceQueue(max_size=2, max_per_tenant=2)
    a = _auth("t-a", "u-1")
    b = _auth("t-b", "u-2")

    job_a = queue.enqueue(a, profile_id="xiyansql-fast")
    queue.enqueue(a, profile_id="xiyansql-fast")

    with pytest.raises(QueueFullError):
        queue.enqueue(b, profile_id="xiyansql-fast")

    with pytest.raises(AuthorizationError):
        queue.get_job(job_a.job_id, auth=b)
    assert queue.get_job(job_a.job_id, auth=a).job_id == job_a.job_id
