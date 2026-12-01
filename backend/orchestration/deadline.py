"""Monotonic deadline and cooperative cancellation with noninterruptible lease safety (V2/F5.10)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from enum import StrEnum

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ExecutionError


class ExecutionPhase(StrEnum):
    QUEUED = "queued"
    RUNNING_NONINTERRUPTIBLE = "running_noninterruptible"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class CancellationToken(Contract):
    """Immutable snapshot of cooperative cancellation and monotonic deadline state."""

    request_id: str = Field(min_length=1)
    deadline_seconds: float = Field(gt=0.0)
    cancelled: bool = False
    phase: ExecutionPhase = ExecutionPhase.QUEUED
    cancel_requested_while_running: bool = False


class DeadlineController:
    """Thread-safe cooperative cancel/deadline guard preserving lease until model finishes."""

    def __init__(
        self,
        *,
        request_id: str,
        deadline_seconds: float,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if deadline_seconds <= 0.0:
            raise ValueError("deadline_seconds pozitif olmalıdır.")
        self._request_id = request_id
        self._deadline_seconds = deadline_seconds
        self._clock = clock or time.monotonic
        self._started_at = self._clock()
        self._lock = threading.Lock()
        self._cancelled = False
        self._phase = ExecutionPhase.QUEUED
        self._cancel_while_running = False

    def remaining_seconds(self) -> float:
        return max(0.0, self._deadline_seconds - (self._clock() - self._started_at))

    def snapshot(self) -> CancellationToken:
        with self._lock:
            return CancellationToken(
                request_id=self._request_id,
                deadline_seconds=self._deadline_seconds,
                cancelled=self._cancelled,
                phase=self._phase,
                cancel_requested_while_running=self._cancel_while_running,
            )

    def cancel(self) -> CancellationToken:
        """Cancel immediately if queued; record pending cancel if model is noninterruptible."""
        with self._lock:
            self._cancelled = True
            if self._phase is ExecutionPhase.QUEUED:
                self._phase = ExecutionPhase.CANCELLED
            elif self._phase is ExecutionPhase.RUNNING_NONINTERRUPTIBLE:
                self._cancel_while_running = True
            return CancellationToken(
                request_id=self._request_id,
                deadline_seconds=self._deadline_seconds,
                cancelled=self._cancelled,
                phase=self._phase,
                cancel_requested_while_running=self._cancel_while_running,
            )

    def begin_noninterruptible(self) -> None:
        """Enter noninterruptible model execution; refuses entry if already cancelled/expired."""
        with self._lock:
            if self._cancelled:
                raise ExecutionError("İstek kuyrukta iptal edildi.")
            if self.remaining_seconds() <= 0.0:
                raise ExecutionError("İstek zaman aşımı süresi doldu.")
            self._phase = ExecutionPhase.RUNNING_NONINTERRUPTIBLE

    def finish_noninterruptible(self) -> CancellationToken:
        """Leave noninterruptible model execution and transition to CANCELLED or COMPLETED."""
        with self._lock:
            self._phase = ExecutionPhase.CANCELLED if self._cancelled else ExecutionPhase.COMPLETED
            return CancellationToken(
                request_id=self._request_id,
                deadline_seconds=self._deadline_seconds,
                cancelled=self._cancelled,
                phase=self._phase,
                cancel_requested_while_running=self._cancel_while_running,
            )

    def ensure_active(self) -> None:
        """Raise ``ExecutionError`` if cancelled or monotonic deadline elapsed."""
        with self._lock:
            if self._cancelled:
                raise ExecutionError("İstek iptal edildi.")
        if self.remaining_seconds() <= 0.0:
            raise ExecutionError("İstek zaman aşımı süresi doldu.")


__all__ = ["CancellationToken", "DeadlineController", "ExecutionPhase"]
