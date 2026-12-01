"""Deadline- and error-aware retry budget controller (V2/F5.04, ADR-0005, ADR-0006)."""

from __future__ import annotations

import time
from collections.abc import Callable
from enum import StrEnum

from pydantic import Field

from backend.core.contracts import Contract, ValidationReport, Verdict


class RetryBudget(Contract):
    """Bounded retry, candidate, and wall-clock deadline limits (default 3, hard cap 5)."""

    max_attempts: int = Field(default=3, ge=1, le=5)
    deadline_seconds: float = Field(default=15.0, gt=0.0)
    max_total_candidates: int = Field(default=6, ge=1)


class RetryOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    ALLOW_RETRY = "allow_retry"
    TERMINAL_SECURITY = "terminal_security"
    BUDGET_EXHAUSTED = "budget_exhausted"
    DEADLINE_EXPIRED = "deadline_expired"


class RetryTracker:
    """Tracks attempts, candidate costs, and monotonic deadline for a single request."""

    def __init__(
        self,
        budget: RetryBudget | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._budget = budget or RetryBudget()
        self._clock = clock or time.monotonic
        self._started_at = self._clock()
        self._attempts_used = 0
        self._candidates_spent = 0

    @property
    def attempts_used(self) -> int:
        return self._attempts_used

    @property
    def candidates_spent(self) -> int:
        return self._candidates_spent

    @property
    def remaining_seconds(self) -> float:
        return max(0.0, self._budget.deadline_seconds - (self._clock() - self._started_at))

    def record_validation(
        self,
        report: ValidationReport,
        *,
        candidate_cost: int = 1,
    ) -> RetryOutcome:
        """Consume attempt/candidate cost and decide whether another retry is permitted."""
        self._attempts_used += 1
        self._candidates_spent += max(1, candidate_cost)

        if report.verdict is Verdict.APPROVED:
            return RetryOutcome.SUCCEEDED
        # ADR-0005: Security violations are terminal and NEVER retried.
        if report.verdict is Verdict.REJECTED:
            return RetryOutcome.TERMINAL_SECURITY
        if self.remaining_seconds <= 0.0:
            return RetryOutcome.DEADLINE_EXPIRED
        if (
            self._attempts_used >= self._budget.max_attempts
            or self._candidates_spent >= self._budget.max_total_candidates
        ):
            return RetryOutcome.BUDGET_EXHAUSTED
        return RetryOutcome.ALLOW_RETRY


__all__ = ["RetryBudget", "RetryOutcome", "RetryTracker"]
