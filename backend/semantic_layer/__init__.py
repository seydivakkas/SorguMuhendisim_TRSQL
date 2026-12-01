"""L4 — Semantic Layer: resolves metric words (``net satış``, ``ciro``) to
approved, versioned :class:`MetricDefinition` objects and deterministic KPI
SQL templates so the model never invents how a business metric is computed.
"""

from __future__ import annotations

from backend.semantic_layer.dependencies import MetricDAG, build_metric_dag
from backend.semantic_layer.dimensions import DimensionLevel, DimensionRegistry, DimensionSpec
from backend.semantic_layer.formulas import (
    DivisionByZeroPolicy,
    FormulaBinary,
    FormulaLeaf,
    FormulaNode,
    FormulaOp,
    evaluate_formula,
    formula_references,
)
from backend.semantic_layer.lineage import (
    LineageEdge,
    LineageGraph,
    LineageNode,
    build_metric_lineage,
)
from backend.semantic_layer.registry import (
    ApprovalStatus,
    MetricRegistry,
    MetricVersion,
    compute_metric_source_hash,
)
from backend.semantic_layer.resolver import SemanticLayer
from backend.semantic_layer.templates import (
    MetricTemplate,
    MetricTemplateRegistry,
    TemplateMatch,
    default_metric_templates,
)
from backend.semantic_layer.templates_v2 import (
    CompiledKpiPlan,
    KpiTemplateMatchV2,
    compile_kpi_without_llm,
)
from backend.semantic_layer.units import (
    FxRateTable,
    MonetaryAmount,
    OfflineFxRate,
    UnitDimension,
    UnitSpec,
    add_quantities,
)

__all__ = [
    "ApprovalStatus",
    "CompiledKpiPlan",
    "DimensionLevel",
    "DimensionRegistry",
    "DimensionSpec",
    "DivisionByZeroPolicy",
    "FormulaBinary",
    "FormulaLeaf",
    "FormulaNode",
    "FormulaOp",
    "FxRateTable",
    "KpiTemplateMatchV2",
    "LineageEdge",
    "LineageGraph",
    "LineageNode",
    "MetricDAG",
    "MetricRegistry",
    "MetricTemplate",
    "MetricTemplateRegistry",
    "MetricVersion",
    "MonetaryAmount",
    "OfflineFxRate",
    "SemanticLayer",
    "TemplateMatch",
    "UnitDimension",
    "UnitSpec",
    "add_quantities",
    "build_metric_dag",
    "build_metric_lineage",
    "compile_kpi_without_llm",
    "compute_metric_source_hash",
    "default_metric_templates",
    "evaluate_formula",
    "formula_references",
]
