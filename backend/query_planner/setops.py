"""Arity- and type-checked UNION / UNION ALL / INTERSECT / EXCEPT planner (V2/F2.10)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.core import Contract
from backend.query_planner.logical_plan import (
    LogicalPlanTypeError,
    LogicalPlanV2,
    TypedFieldSpec,
    _is_numeric_like,
)

SetOpKind = Literal["UNION", "UNION_ALL", "INTERSECT", "EXCEPT"]


class SetOpSpec(Contract):
    """Typed relational set operation tying two compatible :class:`LogicalPlanV2` branches."""

    op: SetOpKind
    left_plan_id: str = Field(min_length=1)
    right_plan_id: str = Field(min_length=1)
    output_schema: tuple[TypedFieldSpec, ...]
    preserves_duplicates: bool


def plan_set_operation(
    op: SetOpKind,
    left: LogicalPlanV2,
    right: LogicalPlanV2,
) -> SetOpSpec:
    """Validate equal scope, arity, and compatible output types across two branches."""
    if left.scope_hash != right.scope_hash:
        raise LogicalPlanTypeError(
            "Küme işlemindeki dallar aynı yetki kapsamına (scope_hash) sahip olmalıdır."
        )
    if len(left.output_columns) != len(right.output_columns):
        raise LogicalPlanTypeError(
            f"{op} işlemi sütun sayısı (arity) uyuşmuyor: "
            f"{len(left.output_columns)} != {len(right.output_columns)}"
        )

    out_fields: list[TypedFieldSpec] = []
    for lcol, rcol in zip(left.output_columns, right.output_columns, strict=True):
        if lcol.sql_type == rcol.sql_type:
            merged_type = lcol.sql_type
        elif _is_numeric_like(lcol.sql_type) and _is_numeric_like(rcol.sql_type):
            merged_type = "numeric"
        else:
            raise LogicalPlanTypeError(
                f"{op} sütun tipleri uyumsuz: {lcol.name} ({lcol.sql_type}) vs {rcol.name} ({rcol.sql_type})"
            )
        out_fields.append(TypedFieldSpec(name=lcol.name, sql_type=merged_type))

    return SetOpSpec(
        op=op,
        left_plan_id=left.plan_id,
        right_plan_id=right.plan_id,
        output_schema=tuple(out_fields),
        preserves_duplicates=(op == "UNION_ALL"),
    )


__all__ = [
    "SetOpKind",
    "SetOpSpec",
    "plan_set_operation",
]
