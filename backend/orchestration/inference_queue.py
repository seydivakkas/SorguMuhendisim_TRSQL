"""Bounded FIFO inference queue with tenant fairness and backpressure (V2/F5.09)."""

from __future__ import annotations

import threading
import uuid
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field

from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError, TRSQLError


class QueueFullError(TRSQLError):
    """Raised when the inference queue hits total or per-tenant capacity (429/503)."""


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class InferenceJob(Contract):
    """Immutable snapshot of a queued or running inference request."""

    job_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    status: JobStatus = JobStatus.QUEUED
    enqueued_at: datetime


class BoundedInferenceQueue:
    """Thread-safe bounded queue with round-robin tenant fairness and per-tenant isolation."""

    def __init__(self, *, max_size: int = 16, max_per_tenant: int = 4) -> None:
        if max_size <= 0 or max_per_tenant <= 0:
            raise ValueError("max_size ve max_per_tenant pozitif olmalıdır.")
        self._max_size = max_size
        self._max_per_tenant = max_per_tenant
        self._lock = threading.Lock()
        self._tenant_queues: dict[str, deque[str]] = {}
        self._tenant_order: deque[str] = deque()
        self._jobs: dict[str, InferenceJob] = {}
        self._queued_count = 0

    @property
    def queued_count(self) -> int:
        with self._lock:
            return self._queued_count

    def enqueue(
        self,
        auth: AuthContext,
        *,
        profile_id: str,
        now: Callable[[], datetime] | None = None,
    ) -> InferenceJob:
        """Enqueue a job for ``auth`` or raise ``QueueFullError`` under backpressure."""
        with self._lock:
            if self._queued_count >= self._max_size:
                raise QueueFullError("Çıkarım kuyruğu dolu; lütfen daha sonra tekrar deneyin.")
            t_queue = self._tenant_queues.setdefault(auth.tenant_id, deque())
            if len(t_queue) >= self._max_per_tenant:
                raise QueueFullError(
                    "Kiracı için eşzamanlı kuyruk kotası aşıldı; lütfen daha sonra tekrar deneyin."
                )

            job = InferenceJob(
                job_id=uuid.uuid4().hex,
                tenant_id=auth.tenant_id,
                user_id=auth.user_id,
                profile_id=profile_id,
                status=JobStatus.QUEUED,
                enqueued_at=(now() if now is not None else datetime.now(UTC)),
            )
            self._jobs[job.job_id] = job
            if not t_queue:
                self._tenant_order.append(auth.tenant_id)
            t_queue.append(job.job_id)
            self._queued_count += 1
            return job

    def dequeue(self) -> InferenceJob | None:
        """Dequeue the next job fairly across tenants while preserving per-tenant FIFO order."""
        with self._lock:
            while self._tenant_order:
                tid = self._tenant_order.popleft()
                t_queue = self._tenant_queues.get(tid)
                if not t_queue:
                    continue
                job_id = t_queue.popleft()
                self._queued_count -= 1
                if t_queue:
                    self._tenant_order.append(tid)
                job = self._jobs[job_id]
                if job.status is JobStatus.CANCELLED:
                    continue
                running = job.model_copy(update={"status": JobStatus.RUNNING})
                self._jobs[job_id] = running
                return running
            return None

    def get_job(self, job_id: str, *, auth: AuthContext) -> InferenceJob:
        """Read job state strictly enforcing ``auth.tenant_id`` isolation."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.tenant_id != auth.tenant_id:
                raise AuthorizationError("İş kaydı bulunamadı veya bu kiracı için yetkili değil.")
            return job

    def complete_job(self, job_id: str, *, failed: bool = False) -> InferenceJob:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(f"Bilinmeyen job_id: {job_id}")
            new_status = JobStatus.FAILED if failed else JobStatus.COMPLETED
            updated = job.model_copy(update={"status": new_status})
            self._jobs[job_id] = updated
            return updated


__all__ = ["BoundedInferenceQueue", "InferenceJob", "JobStatus", "QueueFullError"]
