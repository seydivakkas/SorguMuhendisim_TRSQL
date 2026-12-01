"""Database cost and row quota enforcement helpers for L6 PolicyEngine (V2/F8.11)."""

from __future__ import annotations

from backend.core.contracts import ResourceQuota
from backend.core.errors import TRSQLError


class DbCostQuotaError(TRSQLError):
    """Raised when an estimated database query cost exceeds the tenant's quota."""


def enforce_db_cost_quota(
    estimated_cost: float,
    quota: ResourceQuota,
    *,
    requested_row_cap: int,
    max_rows_ceiling: int,
) -> int:
    """Validate ``estimated_cost`` against ``quota.max_db_cost`` and return bounded row cap."""
    if estimated_cost < 0:
        raise ValueError("Tahmini maliyet negatif olamaz.")
    if estimated_cost > quota.max_db_cost:
        raise DbCostQuotaError(
            f"Tahmini veritabanı maliyeti ({estimated_cost:.2f}) "
            f"kota sınırını ({quota.max_db_cost:.2f}) aşıyor."
        )
    if requested_row_cap < 1 or max_rows_ceiling < 1:
        raise ValueError("Satır sınırı en az 1 olmalıdır.")
    return min(requested_row_cap, max_rows_ceiling)


__all__ = [
    "DbCostQuotaError",
    "enforce_db_cost_quota",
]
