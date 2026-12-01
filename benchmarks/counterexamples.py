"""Synthetic in-memory SQLite counterexample SQL differential testing (V2/F3.10).

Evaluates pairs of candidate SQL queries over small synthetic DB variants
(baseline, NULL traps, duplicate rows, temporal/numeric boundaries, empty tables)
without ever touching a production database. Equality across all tested fixtures
is reported conservatively as ``INDISTINGUISHABLE_ON_FIXTURES`` — never as a
proof of general SQL equivalence.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import Field

from backend.core import Contract, SecurityViolation

VariantKind = Literal["baseline", "null_trap", "duplicate", "boundary", "empty"]
CounterexampleVerdict = Literal["DIFFERENT", "INDISTINGUISHABLE_ON_FIXTURES"]

_ALLOWED_READONLY_ACTIONS = frozenset(
    {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
)


class SyntheticDbVariant(Contract):
    """Self-contained synthetic in-memory database variant."""

    fixture_id: str = Field(min_length=1)
    variant_kind: VariantKind
    ddl: tuple[str, ...] = Field(min_length=1)
    seed_sql: tuple[str, ...] = ()
    target_dsn: str = ":memory:"


class CounterexampleDiff(Contract):
    """Distinguishing fixture where two queries produced unequal outputs."""

    fixture_id: str
    variant_kind: VariantKind
    left_rows: tuple[tuple[Any, ...], ...]
    right_rows: tuple[tuple[Any, ...], ...]


class CounterexampleSuite(Contract):
    """Outcome of running synthetic counterexample variants over two SQL queries."""

    verdict: CounterexampleVerdict
    general_equivalence_proven: Literal[False] = False
    fixtures_tested: int = Field(ge=0)
    distinguishing_fixture: CounterexampleDiff | None = None
    diffs: tuple[CounterexampleDiff, ...] = ()
    reason: str


def _row_sort_key(row: tuple[Any, ...]) -> tuple[tuple[str, str], ...]:
    return tuple((type(v).__name__, repr(v)) for v in row)


def _normalize_rows(
    rows: list[tuple[Any, ...]],
    *,
    order_sensitive: bool,
) -> tuple[tuple[Any, ...], ...]:
    typed_rows = [tuple(r) for r in rows]
    if order_sensitive:
        return tuple(typed_rows)
    return tuple(sorted(typed_rows, key=_row_sort_key))


def _readonly_authorizer(
    action_code: int,
    _arg1: str | None,
    _arg2: str | None,
    _db_name: str | None,
    _trigger: str | None,
) -> int:
    if action_code in _ALLOWED_READONLY_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _execute_in_synthetic_variant(variant: SyntheticDbVariant, sql: str) -> list[tuple[Any, ...]]:
    if variant.target_dsn != ":memory:":
        raise SecurityViolation(
            "Karşı-örnek testi yalnız sentetik ':memory:' veritabanında çalıştırılabilir; üretim DSN yasak."
        )
    conn = sqlite3.connect(":memory:")
    try:
        for stmt in variant.ddl:
            conn.execute(stmt)
        for seed in variant.seed_sql:
            conn.execute(seed)
        conn.commit()
        conn.set_authorizer(_readonly_authorizer)
        cursor = conn.execute(sql)
        return cursor.fetchall()
    finally:
        conn.set_authorizer(None)
        conn.close()


def find_counterexamples(
    left_sql: str,
    right_sql: str,
    *,
    variants: Sequence[SyntheticDbVariant],
    order_sensitive: bool = False,
) -> CounterexampleSuite:
    """Test two SQL queries across synthetic DB variants to detect semantic differences."""
    if not variants:
        raise ValueError("En az bir sentetik veritabanı varyantı gereklidir.")

    diffs: list[CounterexampleDiff] = []
    for variant in variants:
        left_raw = _execute_in_synthetic_variant(variant, left_sql)
        right_raw = _execute_in_synthetic_variant(variant, right_sql)
        left_norm = _normalize_rows(left_raw, order_sensitive=order_sensitive)
        right_norm = _normalize_rows(right_raw, order_sensitive=order_sensitive)
        if left_norm != right_norm:
            diffs.append(
                CounterexampleDiff(
                    fixture_id=variant.fixture_id,
                    variant_kind=variant.variant_kind,
                    left_rows=left_norm,
                    right_rows=right_norm,
                )
            )

    if diffs:
        first = diffs[0]
        return CounterexampleSuite(
            verdict="DIFFERENT",
            general_equivalence_proven=False,
            fixtures_tested=len(variants),
            distinguishing_fixture=first,
            diffs=tuple(diffs),
            reason=(
                f"'{first.fixture_id}' ({first.variant_kind}) varyantında iki sorgu farklı sonuç üretti."
            ),
        )

    return CounterexampleSuite(
        verdict="INDISTINGUISHABLE_ON_FIXTURES",
        general_equivalence_proven=False,
        fixtures_tested=len(variants),
        distinguishing_fixture=None,
        diffs=(),
        reason=(
            f"Test edilen {len(variants)} sentetik varyantta fark bulunmadı; "
            "ancak tek/sınırlı DB eşitliği genel SQL eşdeğerliğini kanıtlamaz."
        ),
    )


__all__ = [
    "CounterexampleDiff",
    "CounterexampleSuite",
    "CounterexampleVerdict",
    "SyntheticDbVariant",
    "VariantKind",
    "find_counterexamples",
]
