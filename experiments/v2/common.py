"""Shared contracts and ID hashing helpers for V2 experiment runners (V2/F10.01, V2/F10.02)."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from pydantic import Field

from backend.core import Contract


def hash_example_ids(example_ids: Sequence[str]) -> str:
    """Compute canonical SHA-256 over ordered example IDs for V1/V2 matched-ID parity."""
    payload = "\n".join(example_ids).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class BenchmarkRun(Contract):
    """Auditable V2 benchmark execution summary never mutating D0-D8 historical runs."""

    run_id: str = Field(min_length=1)
    profile_name: str = Field(pattern=r"^V2-[A-Za-z0-9_.-]+$")
    dataset_name: str = Field(min_length=1)
    license_name: str = Field(min_length=1)
    eval_only: bool
    commercial_use: bool
    expected_count: int = Field(gt=0)
    evaluated_count: int = Field(ge=0)
    ex_correct: int = Field(ge=0)
    ex_denominator: int = Field(ge=0)
    ex_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    example_ids_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    is_full_dataset: bool
    matched_v1_run_id: str | None = None
    difficulty_counts: dict[str, int] = Field(default_factory=dict)


__all__ = [
    "BenchmarkRun",
    "hash_example_ids",
]
