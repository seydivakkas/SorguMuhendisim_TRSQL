"""Tests for V2/F5.04 — Adaptive Retry Budget (repairable pass vs SECURITY terminal)."""

from __future__ import annotations

import pytest

from backend.core.contracts import (
    CheckName,
    CheckResult,
    Dialect,
    Severity,
    SQLCandidate,
    ValidationReport,
)
from backend.orchestration import RetryBudget, RetryOutcome, RetryTracker


def _report(severity: Severity | None) -> ValidationReport:
    cand = SQLCandidate(sql="SELECT 1", dialect=Dialect.SQLITE, model_id="fake", attempt=1)
    if severity is None:
        return ValidationReport(
            candidate=cand,
            checks=(CheckResult(check=CheckName.SYNTAX, passed=True),),
        )
    return ValidationReport(
        candidate=cand,
        checks=(CheckResult(check=CheckName.SYNTAX, passed=False, severity=severity, message="err"),),
    )


def test_v2_f5_04_repairable_error_passes_on_second_attempt_within_budget() -> None:
    """V2-T-F5.04-01: Repairable error allows retry and passes on attempt 2."""
    now = [100.0]
    tracker = RetryTracker(
        RetryBudget(max_attempts=3, deadline_seconds=15.0, max_total_candidates=6),
        clock=lambda: now[0],
    )
    assert tracker.record_validation(_report(Severity.REPAIRABLE)) is RetryOutcome.ALLOW_RETRY
    now[0] += 2.0
    assert tracker.record_validation(_report(None)) is RetryOutcome.SUCCEEDED
    assert tracker.attempts_used == 2
    assert tracker.remaining_seconds == pytest.approx(13.0)


def test_v2_f5_04_security_violation_is_terminal_and_max_attempts_capped_at_5() -> None:
    """V2-T-F5.04-02: SECURITY verdict returns terminal stop with zero retries."""
    tracker = RetryTracker(RetryBudget(max_attempts=3, deadline_seconds=15.0))
    assert tracker.record_validation(_report(Severity.SECURITY)) is RetryOutcome.TERMINAL_SECURITY
    assert tracker.attempts_used == 1

    # Hard cap 5 enforced on RetryBudget
    with pytest.raises(ValueError):
        RetryBudget(max_attempts=6)
