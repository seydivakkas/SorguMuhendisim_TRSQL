"""Single-owner GPU lease manager and separated process/device VRAM tracking (V2/F5.08)."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ExecutionError


class VramMeasurement(Contract):
    """Explicit separation between process VRAM usage and total device/WDDM usage."""

    process_used_mib: int = Field(ge=0)
    device_used_mib: int | None = Field(default=None, ge=0)
    device_total_mib: int | None = Field(default=None, ge=0)
    wddm_baseline_mib: int = Field(default=0, ge=0)


class ResourceLease(Contract):
    """Immutable record of an acquired GPU inference lease."""

    lease_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    model_key: str = Field(min_length=1)
    vram_budget_mib: int = Field(gt=0)
    acquired_at: datetime
    released: bool = False


class GpuLeaseManager:
    """Thread-safe single-GPU-owner lease manager preventing simultaneous 8 GB residency."""

    def __init__(self, *, max_process_vram_mib: int = 6800) -> None:
        if max_process_vram_mib <= 0:
            raise ValueError("max_process_vram_mib pozitif olmalıdır.")
        self._max_process_vram_mib = max_process_vram_mib
        self._gpu_lock = threading.Lock()
        self._loaded_model: str | None = None
        self._active_lease: ResourceLease | None = None
        self._events: list[str] = []

    @property
    def max_process_vram_mib(self) -> int:
        return self._max_process_vram_mib

    @property
    def loaded_model(self) -> str | None:
        return self._loaded_model

    @property
    def active_lease(self) -> ResourceLease | None:
        return self._active_lease

    @property
    def events(self) -> tuple[str, ...]:
        return tuple(self._events)

    @contextmanager
    def acquire(
        self,
        *,
        owner_id: str,
        model_key: str,
        vram_budget_mib: int,
        unload_cb: Callable[[str], None] | None = None,
        load_cb: Callable[[str], None] | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> Iterator[ResourceLease]:
        """Serialize GPU loads (`unload -> lease -> load`) and always release on OOM/cancel."""
        if vram_budget_mib > self._max_process_vram_mib:
            raise ExecutionError(
                f"Model '{model_key}' VRAM bütçesi ({vram_budget_mib} MiB) "
                f"sınırı aşıyor ({self._max_process_vram_mib} MiB)."
            )

        self._gpu_lock.acquire()
        lease_obj = ResourceLease(
            lease_id=uuid.uuid4().hex,
            owner_id=owner_id,
            model_key=model_key,
            vram_budget_mib=vram_budget_mib,
            acquired_at=(now() if now is not None else datetime.now(UTC)),
            released=False,
        )
        try:
            if self._loaded_model is not None and self._loaded_model != model_key:
                prev = self._loaded_model
                self._events.append(f"unload:{prev}")
                if unload_cb is not None:
                    unload_cb(prev)
                self._loaded_model = None

            self._active_lease = lease_obj
            self._events.append(f"lease:{model_key}")
            if self._loaded_model != model_key:
                self._events.append(f"load:{model_key}")
                if load_cb is not None:
                    load_cb(model_key)
                self._loaded_model = model_key
            yield lease_obj
        except BaseException:
            # On OOM or cancellation during load/inference, clear loaded marker so state stays clean.
            if self._loaded_model == model_key:
                self._loaded_model = None
            raise
        finally:
            self._active_lease = lease_obj.model_copy(update={"released": True})
            self._events.append(f"release:{model_key}")
            self._gpu_lock.release()


__all__ = ["GpuLeaseManager", "ResourceLease", "VramMeasurement"]
