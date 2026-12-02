"""Runtime GPU lease, VRAM ceiling, and model profile swap service (Feature #6 / F11.09)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from uuid import uuid4

from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    ConfigError,
    RuntimeLeaseInfoDTO,
    RuntimeProfileOptionDTO,
    RuntimeViewDTO,
)
from backend.model_engine import GpuLeaseManager, query_nvidia_smi_vram_mb

_OPERATOR_ROLES = frozenset({"admin", "operator"})
_HARD_VRAM_CEILING_MIB = 8192


class RuntimeSwapConflictError(ConfigError):
    """Raised when an active GPU lease prevents profile swapping."""


class _ProfileSpec:
    __slots__ = ("display_name", "estimated_vram_mib", "license_compliant", "profile_id")

    def __init__(
        self,
        *,
        profile_id: str,
        display_name: str,
        estimated_vram_mib: int,
        license_compliant: bool,
    ) -> None:
        self.profile_id = profile_id
        self.display_name = display_name
        self.estimated_vram_mib = estimated_vram_mib
        self.license_compliant = license_compliant


_DEFAULT_PROFILES: tuple[_ProfileSpec, ...] = (
    _ProfileSpec(
        profile_id="hati-q4",
        display_name="Hati-Glint-SQL-9B (Q4_K_M)",
        estimated_vram_mib=6144,
        license_compliant=True,
    ),
    _ProfileSpec(
        profile_id="xiyansql-fast",
        display_name="XiYanSQL-QwenCoder-7B (Q5_K_M)",
        estimated_vram_mib=5632,
        license_compliant=True,
    ),
    _ProfileSpec(
        profile_id="oversize-70b-fp16",
        display_name="Qwen-70B-FP16 (Bütçe Dışı)",
        estimated_vram_mib=140_000,
        license_compliant=True,
    ),
)


class RuntimeControlService:
    """Server-authoritative runtime telemetry & single-GPU lease swap controller."""

    def __init__(
        self,
        *,
        lease_manager: GpuLeaseManager | None = None,
        queue_depth_probe: Callable[[], int | None] | None = None,
        vram_probe: Callable[[], tuple[int, int, int] | None] | None = None,
        active_profile_id: str | None = "hati-q4",
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._lease_mgr = lease_manager or GpuLeaseManager(max_process_vram_mib=6800)
        self._queue_probe = queue_depth_probe
        self._vram_probe = vram_probe
        self._active_profile_id = active_profile_id
        self._audit = audit_sink
        self._lock = threading.Lock()
        self._profiles: dict[str, _ProfileSpec] = {p.profile_id: p for p in _DEFAULT_PROFILES}
        self._current_lease_id: str = f"lease-{uuid4().hex[:10]}"
        self._holder_tenant_id: str | None = None
        self._lease_busy: bool = False

    @property
    def active_profile_id(self) -> str | None:
        with self._lock:
            return self._active_profile_id

    def get_runtime_view(self, auth: AuthContext) -> RuntimeViewDTO:
        """Return runtime status with 8192 MiB ceiling and null for unmeasured telemetry."""
        vram_budget = min(self._lease_mgr.max_process_vram_mib, _HARD_VRAM_CEILING_MIB)
        roles_lower = {r.lower() for r in auth.roles}
        can_swap = bool(roles_lower & _OPERATOR_ROLES)
        is_admin = "admin" in roles_lower

        process_vram: int | None = None
        device_vram: int | None = None
        if self._vram_probe is not None:
            measured = self._vram_probe()
            if measured is not None:
                _total_mb, used_mb, _free_mb = measured
                device_vram = used_mb
        else:
            # Only probe nvidia-smi when explicitly configured; default unmeasured stays None.
            _ = query_nvidia_smi_vram_mb

        queue_depth = self._queue_probe() if self._queue_probe is not None else None

        with self._lock:
            active_profile = self._active_profile_id
            lease_info: RuntimeLeaseInfoDTO | None = None
            mgr_lease = self._lease_mgr.active_lease
            if mgr_lease is not None and not mgr_lease.released:
                holder = mgr_lease.owner_id
                if holder != auth.tenant_id and not is_admin:
                    holder = "***redacted***"
                lease_info = RuntimeLeaseInfoDTO(
                    lease_id=mgr_lease.lease_id,
                    holder_tenant_id=holder,
                    active_model_id=mgr_lease.model_key,
                )
            elif active_profile is not None:
                holder = self._holder_tenant_id or auth.tenant_id
                if holder != auth.tenant_id and not is_admin:
                    holder = "***redacted***"
                lease_info = RuntimeLeaseInfoDTO(
                    lease_id=self._current_lease_id,
                    holder_tenant_id=holder,
                    active_model_id=active_profile,
                )

            options = tuple(
                RuntimeProfileOptionDTO(
                    profile_id=p.profile_id,
                    display_name=p.display_name,
                    estimated_vram_mib=p.estimated_vram_mib,
                    license_compliant=p.license_compliant,
                )
                for p in self._profiles.values()
                if p.estimated_vram_mib <= vram_budget
            )

        return RuntimeViewDTO(
            active_profile_id=active_profile,
            available_profiles=options,
            vram_budget_mib=vram_budget,
            process_vram_mib=process_vram,
            device_vram_mib=device_vram,
            queue_depth=queue_depth,
            active_lease=lease_info,
            can_swap_model=can_swap,
        )

    def swap_profile(
        self,
        auth: AuthContext,
        *,
        target_profile_id: str,
        expected_lease_id: str | None = None,
    ) -> RuntimeViewDTO:
        """Swap active model profile enforcing operator/admin role, lease lock, and VRAM budget."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _OPERATOR_ROLES):
            raise AuthorizationError("Model profili değiştirmek için operatör veya yönetici yetkisi gerekir.")

        vram_budget = min(self._lease_mgr.max_process_vram_mib, _HARD_VRAM_CEILING_MIB)
        with self._lock:
            spec = self._profiles.get(target_profile_id)
            if spec is None:
                raise ValueError(f"Bilinmeyen çalışma profili: {target_profile_id}")
            if not spec.license_compliant:
                raise ValueError(f"Profil '{target_profile_id}' ticari/lisans uyumlu değil.")
            if spec.estimated_vram_mib > vram_budget:
                raise ValueError(
                    f"Profil '{target_profile_id}' VRAM bütçesini ({vram_budget} MiB) aşıyor "
                    f"({spec.estimated_vram_mib} MiB)."
                )
            mgr_lease = self._lease_mgr.active_lease
            if mgr_lease is not None and not mgr_lease.released:
                raise RuntimeSwapConflictError("Etkin GPU çıkarım kiralaması sürerken model değiştirilemez.")
            if self._lease_busy:
                raise RuntimeSwapConflictError("Etkin çıkarım kiralaması sürerken model değiştirilemez.")
            if expected_lease_id is not None and expected_lease_id != self._current_lease_id:
                raise RuntimeSwapConflictError("GPU kiralama kimliği güncel değil; durumu yenileyin.")

            with self._lease_mgr.acquire(
                owner_id=auth.tenant_id,
                model_key=spec.profile_id,
                vram_budget_mib=spec.estimated_vram_mib,
            ):
                self._active_profile_id = spec.profile_id
                self._current_lease_id = f"lease-{uuid4().hex[:10]}"
                self._holder_tenant_id = auth.tenant_id

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="runtime_swap",
                    status="swapped",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"target_profile_id": target_profile_id},
                )
            )
        return self.get_runtime_view(auth)


__all__ = ["RuntimeControlService", "RuntimeSwapConflictError"]
