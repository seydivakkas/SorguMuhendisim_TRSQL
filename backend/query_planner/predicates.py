"""Typed parameterized filter predicates with NULL-safe and half-open temporal rules (V2/F2.06)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from backend.core import ColumnRef, Contract, FilterPredicate, ScopedSchemaRef
from backend.query_planner.logical_plan import LogicalPlanTypeError

PredicateOp = Literal["=", "!=", "<", "<=", ">", ">=", "IS_NULL", "IS_NOT_NULL", "IN", "LIKE"]
ParamValue = str | int | float | bool | date | datetime


class BoundParameter(Contract):
    """Typed named parameter bound outside SQL literals."""

    name: str = Field(min_length=1)
    value: ParamValue


class PredicateSpec(Contract):
    """Validated predicate bundle paired with typed bound parameters."""

    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    predicates: tuple[FilterPredicate, ...] = ()
    parameters: tuple[BoundParameter, ...] = ()


def _find_column(table_name: str, col_name: str, scoped: ScopedSchemaRef) -> tuple[str, str, str]:
    tkey = table_name.strip().lower()
    ckey = col_name.strip().lower()
    for tbl in scoped.tables:
        if tbl.qualified_name.lower() == tkey or tbl.table_name.lower() == tkey:
            for col in tbl.columns:
                if col.name.lower() == ckey:
                    return tbl.qualified_name, col.name, col.data_type.lower()
    raise LogicalPlanTypeError(f"Filtre sütunu kapsam içinde değil: {table_name}.{col_name}")


def _is_temporal_dtype(dtype: str) -> bool:
    return any(tok in dtype for tok in ("date", "time", "stamp"))


def _is_numeric_dtype(dtype: str) -> bool:
    return any(tok in dtype for tok in ("int", "dec", "num", "float", "double", "real", "money"))


def plan_predicates(
    *,
    filters: Sequence[tuple[str, str, PredicateOp, object]] = (),
    temporal_ranges: Sequence[tuple[str, str, date | datetime, date | datetime]] = (),
    scoped: ScopedSchemaRef,
) -> PredicateSpec:
    """Build parameterized filter predicates enforcing 3VL NULL rules and half-open ``[start, end)`` dates."""
    predicates: list[FilterPredicate] = []
    params: list[BoundParameter] = []
    idx = 1

    for tname, cname, op, raw_val in filters:
        qtable, col, dtype = _find_column(tname, cname, scoped)
        ref = ColumnRef(table=qtable, column=col)

        if op in {"IS_NULL", "IS_NOT_NULL"}:
            if raw_val is not None:
                raise LogicalPlanTypeError(f"{op} operatörü değer alamaz.")
            predicates.append(FilterPredicate(left=ref, op=op))
            continue

        if raw_val is None:
            raise LogicalPlanTypeError(
                f"NULL değeriyle '{op}' karşılaştırması yapılamaz; IS_NULL veya IS_NOT_NULL kullanın."
            )

        if op == "IN":
            if not isinstance(raw_val, (list, tuple)) or not raw_val:
                raise LogicalPlanTypeError("IN filtresi boş olmayan bir liste gerektirir.")
            safe_vals: list[str | int | float] = []
            for v in raw_val:
                if not isinstance(v, (str, int, float)) or isinstance(v, bool):
                    raise LogicalPlanTypeError("IN filtresi geçersiz parametre türü içeriyor.")
                safe_vals.append(v)
            predicates.append(FilterPredicate(left=ref, op="IN", right_values=tuple(safe_vals)))
            for sv in safe_vals:
                params.append(BoundParameter(name=f"p_{idx}", value=sv))
                idx += 1
            continue

        if not isinstance(raw_val, (str, int, float, bool)):
            raise LogicalPlanTypeError(
                "Serbest ifade veya karmaşık nesne filtre değeri olarak kabul edilmez."
            )

        if _is_numeric_dtype(dtype) and isinstance(raw_val, (str, bool)):
            raise LogicalPlanTypeError(f"Sayısal alan '{col}' ile uyumsuz filtre değeri: {raw_val!r}")

        param_name = f"p_{idx}"
        idx += 1
        params.append(BoundParameter(name=param_name, value=raw_val))
        predicates.append(FilterPredicate(left=ref, op=op, right_literal=raw_val))

    for tname, cname, start_bound, end_bound in temporal_ranges:
        qtable, col, dtype = _find_column(tname, cname, scoped)
        if not _is_temporal_dtype(dtype):
            raise LogicalPlanTypeError(f"Zaman aralığı yalnızca tarih/saat alanında geçerlidir: {col}")
        if end_bound <= start_bound:
            raise LogicalPlanTypeError("Yarı açık zaman aralığında bitiş başlangıçtan büyük olmalıdır.")
        ref = ColumnRef(table=qtable, column=col)
        start_str = start_bound.isoformat()
        end_str = end_bound.isoformat()
        params.append(BoundParameter(name=f"p_{idx}", value=start_bound))
        idx += 1
        params.append(BoundParameter(name=f"p_{idx}", value=end_bound))
        idx += 1
        predicates.append(FilterPredicate(left=ref, op=">=", right_literal=start_str))
        predicates.append(FilterPredicate(left=ref, op="<", right_literal=end_str))

    return PredicateSpec(
        scope_hash=scoped.scope_hash,
        predicates=tuple(predicates),
        parameters=tuple(params),
    )


__all__ = [
    "BoundParameter",
    "PredicateOp",
    "PredicateSpec",
    "plan_predicates",
]
