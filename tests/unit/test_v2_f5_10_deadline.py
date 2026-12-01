"""Tests for V2/F5.10 & V2-X-07 — Monotonic deadline, cooperative cancel, and GPU lease safety."""

from __future__ import annotations

import pytest

from backend.core.errors import ExecutionError
from backend.model_engine import GpuLeaseManager
from backend.orchestration import DeadlineController, ExecutionPhase


def test_v2_f5_10_queued_cancel_works_and_deadline_enforced() -> None:
    """V2-T-F5.10-01: Cancelling a queued request prevents noninterruptible execution."""
    now = [10.0]
    ctrl = DeadlineController(request_id="req-1", deadline_seconds=5.0, clock=lambda: now[0])
    snap = ctrl.cancel()
    assert snap.cancelled is True
    assert snap.phase is ExecutionPhase.CANCELLED

    with pytest.raises(ExecutionError, match="iptal"):
        ctrl.begin_noninterruptible()

    ctrl2 = DeadlineController(request_id="req-2", deadline_seconds=5.0, clock=lambda: now[0])
    now[0] += 6.0
    with pytest.raises(ExecutionError, match="zaman aşımı"):
        ctrl2.begin_noninterruptible()


def test_v2_f5_10_noninterruptible_running_model_holds_lease_until_done() -> None:
    """V2-T-F5.10-02 & V2-X-07: Cancelling during noninterruptible run does not fake early release."""
    lease_mgr = GpuLeaseManager(max_process_vram_mib=6800)
    ctrl = DeadlineController(request_id="req-3", deadline_seconds=15.0)

    with lease_mgr.acquire(owner_id="req-3", model_key="hati-glint-sql-9b", vram_budget_mib=6400):
        ctrl.begin_noninterruptible()
        mid_snap = ctrl.cancel()
        # Still running noninterruptibly; must NOT falsely report CANCELLED or released early
        assert mid_snap.phase is ExecutionPhase.RUNNING_NONINTERRUPTIBLE
        assert mid_snap.cancel_requested_while_running is True
        assert lease_mgr.active_lease is not None
        assert lease_mgr.active_lease.released is False

        end_snap = ctrl.finish_noninterruptible()
        assert end_snap.phase is ExecutionPhase.CANCELLED

    # Once outside the context manager, lease is released
    assert lease_mgr.active_lease is not None
    assert lease_mgr.active_lease.released is True
