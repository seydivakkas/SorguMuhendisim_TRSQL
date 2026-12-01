"""Deterministic result provenance with hidden-column/DSN redaction and truncation honesty (V2/F9.10)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from pydantic import Field

from backend.core import AuthorizationError, Contract, ExecutionResult

_SECRET_SUBSTRINGS = ("://", "password=", "pwd=", "postgres://", "postgresql://", "@")


class ResultProvenance(Contract):
    """Cryptographic audit & lineage trail attached to an L8 analytical result."""

    request_id: str = Field(min_length=1)
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    metric_versions: tuple[str, ...] = ()
    row_count: int = Field(ge=0)
    truncated: bool
    is_complete_result: bool
    completeness_notice: str | None = None
    lineage_labels: tuple[str, ...] = ()
    redacted_sources_count: int = Field(ge=0)
    generated_at: datetime


def _contains_secret_or_denied(label: str, denied_lower: frozenset[str]) -> bool:
    low = label.strip().lower()
    if any(sec in low for sec in _SECRET_SUBSTRINGS):
        return True
    if low in denied_lower:
        return True
    return any(low.endswith(f".{d}") or d == low.rsplit(".", 1)[-1] for d in denied_lower)


def compute_plan_hash(sql: str) -> str:
    """Compute canonical SHA-256 digest of the executed SQL/plan."""
    return hashlib.sha256(sql.strip().encode("utf-8")).hexdigest()


def assert_export_authorized(*, export_allowed: bool) -> None:
    """Enforce fail-closed export authorization before materializing provenance for export."""
    if not export_allowed:
        raise AuthorizationError("Dışa aktarma izni (export) aktif politika tarafından reddedildi.")


def build_result_provenance(
    result: ExecutionResult,
    *,
    request_id: str,
    plan_hash: str,
    schema_hash: str,
    policy_hash: str,
    metric_versions: Sequence[str] = (),
    source_labels: Iterable[str] = (),
    denied_columns: Iterable[str] = (),
    export_requested: bool = False,
    export_allowed: bool = True,
    now: datetime | None = None,
) -> ResultProvenance:
    """Build provenance metadata while redacting denied/DSN labels and flagging partial results."""
    if export_requested:
        assert_export_authorized(export_allowed=export_allowed)

    denied_lower = frozenset(d.strip().lower() for d in denied_columns if d.strip())
    visible_labels: list[str] = []
    redacted = 0

    for label in source_labels:
        if _contains_secret_or_denied(label, denied_lower):
            redacted += 1
            continue
        visible_labels.append(label)

    ts = now or datetime.now(UTC)
    is_complete = not result.truncated
    notice = (
        "Uyarı: Satır limiti nedeniyle sonuçlar kesildi; değerler kısmi sonuçtur, tam toplam değildir."
        if result.truncated
        else None
    )

    return ResultProvenance(
        request_id=request_id,
        plan_hash=plan_hash,
        schema_hash=schema_hash,
        policy_hash=policy_hash,
        metric_versions=tuple(metric_versions),
        row_count=result.row_count,
        truncated=result.truncated,
        is_complete_result=is_complete,
        completeness_notice=notice,
        lineage_labels=tuple(visible_labels),
        redacted_sources_count=redacted,
        generated_at=ts,
    )


__all__ = [
    "ResultProvenance",
    "assert_export_authorized",
    "build_result_provenance",
    "compute_plan_hash",
]
