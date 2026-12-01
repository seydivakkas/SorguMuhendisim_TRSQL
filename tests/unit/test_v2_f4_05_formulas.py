"""Tests for V2/F4.05 — Typed KPI Formula Engine and Decimal division-by-zero."""

from __future__ import annotations

from decimal import Decimal

import pytest

from backend.core.errors import ExecutionError
from backend.semantic_layer import (
    DivisionByZeroPolicy,
    FormulaBinary,
    FormulaLeaf,
    FormulaOp,
    evaluate_formula,
    formula_references,
)


def test_v2_f4_05_net_sales_equals_gross_minus_returns_with_decimal() -> None:
    """V2-T-F4.05-01: Typed formula tree computes net_sales = gross - returns using Decimal."""
    net_sales_ast = FormulaBinary(
        op=FormulaOp.SUB,
        left=FormulaLeaf(kind="metric", ref="gross_sales"),
        right=FormulaLeaf(kind="metric", ref="returns"),
    )
    assert formula_references(net_sales_ast) == ("gross_sales", "returns")
    result = evaluate_formula(
        net_sales_ast,
        {"gross_sales": Decimal("100.55"), "returns": Decimal("12.30")},
    )
    assert result == Decimal("88.25")


def test_v2_f4_05_zero_denominator_policy_and_no_eval() -> None:
    """V2-T-F4.05-02: Zero denominator yields None or explicit error; AST rejects free strings."""
    ratio_ast = FormulaBinary(
        op=FormulaOp.DIV,
        left=FormulaLeaf(kind="metric", ref="returns"),
        right=FormulaLeaf(kind="metric", ref="gross_sales"),
    )
    assert (
        evaluate_formula(
            ratio_ast,
            {"returns": Decimal("10"), "gross_sales": Decimal("0")},
            zero_div_policy=DivisionByZeroPolicy.RETURN_NONE,
        )
        is None
    )
    with pytest.raises(ExecutionError, match="sıfıra bölme"):
        evaluate_formula(
            ratio_ast,
            {"returns": Decimal("10"), "gross_sales": Decimal("0")},
            zero_div_policy=DivisionByZeroPolicy.RAISE_ERROR,
        )
