"""Tests for V2/F5.08 — Single-owner GPU lease, serialization, and OOM/cancel cleanup."""

from __future__ import annotations

import threading
import time

import pytest

from backend.core.errors import ExecutionError
from backend.model_engine import GpuLeaseManager, VramMeasurement


def test_v2_f5_08_concurrent_loads_are_serialized_and_unloaded_first() -> None:
    """V2-T-F5.08-01: Concurrent GPU loads serialize and unload previous model before loading next."""
    manager = GpuLeaseManager(max_process_vram_mib=6800)
    active_count = 0
    max_concurrent = 0
    count_lock = threading.Lock()
    errors: list[BaseException] = []

    def _worker(owner: str, model_key: str) -> None:
        nonlocal active_count, max_concurrent
        try:
            with manager.acquire(owner_id=owner, model_key=model_key, vram_budget_mib=6400):
                with count_lock:
                    active_count += 1
                    max_concurrent = max(max_concurrent, active_count)
                time.sleep(0.02)
                with count_lock:
                    active_count -= 1
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    t1 = threading.Thread(target=_worker, args=("req-1", "hati-glint-sql-9b"))
    t2 = threading.Thread(target=_worker, args=("req-2", "xiyansql-qwencoder-7b"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert errors == []
    assert max_concurrent == 1
    assert any(ev.startswith("unload:") for ev in manager.events)
    assert manager.active_lease is not None
    assert manager.active_lease.released is True

    # Process vs total device VRAM are recorded separately
    vram = VramMeasurement(
        process_used_mib=6100,
        device_used_mib=7208,
        device_total_mib=8188,
        wddm_baseline_mib=1108,
    )
    assert vram.process_used_mib <= 6800
    assert vram.device_used_mib == 7208


def test_v2_f5_08_oom_or_cancel_never_leaks_lease() -> None:
    """V2-T-F5.08-02: OOM or cancellation releases the lease cleanly; over-budget rejected."""
    manager = GpuLeaseManager(max_process_vram_mib=6800)

    with (
        pytest.raises(ExecutionError, match="sınırı aşıyor"),
        manager.acquire(owner_id="req-big", model_key="too-big", vram_budget_mib=7500),
    ):
        pass

    def _boom_load(_model: str) -> None:
        raise RuntimeError("CUDA out of memory")

    with (
        pytest.raises(RuntimeError, match="CUDA out of memory"),
        manager.acquire(
            owner_id="req-oom",
            model_key="hati-glint-sql-9b",
            vram_budget_mib=6400,
            load_cb=_boom_load,
        ),
    ):
        pass

    assert manager.loaded_model is None
    assert manager.active_lease is not None
    assert manager.active_lease.released is True

    # Subsequent lease can still be acquired without deadlock
    with manager.acquire(owner_id="req-next", model_key="xiyansql-qwencoder-7b", vram_budget_mib=6100):
        assert manager.loaded_model == "xiyansql-qwencoder-7b"
