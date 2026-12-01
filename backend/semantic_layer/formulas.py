"""Typed KPI formula AST and Decimal evaluator (V2/F4.05, no eval())."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, model_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError, ExecutionError


class FormulaOp(StrEnum):
    ADD = "add"
    SUB = "sub"
    MUL = "mul"
    DIV = "div"


class DivisionByZeroPolicy(StrEnum):
    RETURN_NONE = "return_none"
    RAISE_ERROR = "raise_error"


class FormulaLeaf(Contract):
    """Metric reference or constant Decimal literal inside a KPI formula tree."""

    kind: Literal["metric", "constant"] = "metric"
    ref: str | None = None
    value: Decimal | None = None

    @model_validator(mode="after")
    def _validate_leaf(self) -> FormulaLeaf:
        if self.kind == "metric" and not (self.ref and self.ref.strip()):
            raise ValueError("Metrik yaprağı için ref alanı zorunludur.")
        if self.kind == "constant" and self.value is None:
            raise ValueError("Sabit yaprağı için Decimal value alanı zorunludur.")
        return self


class FormulaBinary(Contract):
    """Binary arithmetic node combining two typed ``FormulaNode`` subtrees."""

    kind: Literal["op"] = "op"
    op: FormulaOp
    left: FormulaNode
    right: FormulaNode


FormulaNode = Annotated[FormulaLeaf | FormulaBinary, Field(discriminator="kind")]
FormulaBinary.model_rebuild()


def formula_references(node: FormulaNode) -> tuple[str, ...]:
    """Return ordered unique metric IDs referenced by ``node``."""
    refs: list[str] = []

    def _walk(curr: FormulaNode) -> None:
        if isinstance(curr, FormulaLeaf):
            if curr.kind == "metric" and curr.ref and curr.ref not in refs:
                refs.append(curr.ref)
            return
        _walk(curr.left)
        _walk(curr.right)

    _walk(node)
    return tuple(refs)


def evaluate_formula(
    node: FormulaNode,
    values: Mapping[str, Decimal],
    *,
    zero_div_policy: DivisionByZeroPolicy = DivisionByZeroPolicy.RETURN_NONE,
) -> Decimal | None:
    """Evaluate a typed KPI ``FormulaNode`` using exact ``Decimal`` arithmetic."""
    if isinstance(node, FormulaLeaf):
        if node.kind == "constant":
            return node.value
        ref = node.ref or ""
        if ref not in values:
            raise ConfigError(f"Formül değerlendirme için metrik değeri eksik: {ref}")
        return values[ref]

    left_val = evaluate_formula(node.left, values, zero_div_policy=zero_div_policy)
    right_val = evaluate_formula(node.right, values, zero_div_policy=zero_div_policy)
    if left_val is None or right_val is None:
        return None

    if node.op is FormulaOp.ADD:
        return left_val + right_val
    if node.op is FormulaOp.SUB:
        return left_val - right_val
    if node.op is FormulaOp.MUL:
        return left_val * right_val

    if right_val == Decimal("0"):
        if zero_div_policy is DivisionByZeroPolicy.RAISE_ERROR:
            raise ExecutionError("KPI formülünde sıfıra bölme hatası (payda 0).")
        return None
    return left_val / right_val


__all__ = [
    "DivisionByZeroPolicy",
    "FormulaBinary",
    "FormulaLeaf",
    "FormulaNode",
    "FormulaOp",
    "evaluate_formula",
    "formula_references",
]
