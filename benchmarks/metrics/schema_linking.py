"""Column and table linking audit metrics resolving aliases, CTEs, and connector tables (V2/F10.05)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from backend.core.contracts import SchemaSnapshot
from benchmarks.metrics.linking import extract_gold_tables_and_columns


class ColumnLinkingCase(BaseModel):
    """Single column-linking audit case with gold SQL and predicted semantic/connector assets."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(min_length=1)
    gold_sql: str | None = None
    pred_tables: tuple[str, ...] = ()
    pred_columns: tuple[str, ...] = ()
    connector_tables: tuple[str, ...] = ()
    dialect: str = "postgres"


class LinkingAudit(BaseModel):
    """Audited table and column P/R/F1 summary separating connector bridges and N/A missing gold."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_cases: int = Field(ge=0)
    evaluated_table_cases: int = Field(ge=0)
    evaluated_column_cases: int = Field(ge=0)
    missing_gold_cases: tuple[str, ...] = ()
    table_precision: float | None = None
    table_recall: float | None = None
    table_f1: float | None = None
    column_precision: float | None = None
    column_recall: float | None = None
    column_f1: float | None = None
    connector_excluded_count: int = Field(ge=0)


def _prf(tp: int, pred_total: int, gold_total: int) -> tuple[float, float, float]:
    p = tp / pred_total if pred_total > 0 else 0.0
    r = tp / gold_total if gold_total > 0 else 0.0
    f1 = (2.0 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return round(p, 6), round(r, 6), round(f1, 6)


def audit_column_linking(
    cases: Sequence[ColumnLinkingCase],
    schema: SchemaSnapshot | None = None,
) -> LinkingAudit:
    """Compute P/R/F1 excluding empty/unlabelled gold and connector bridge tables from false precision."""
    if not cases:
        raise ValueError("Denetim için en az bir vaka gereklidir.")

    t_tp = 0
    t_pred = 0
    t_gold = 0
    c_tp = 0
    c_pred = 0
    c_gold = 0
    eval_tbl_count = 0
    eval_col_count = 0
    missing_gold: list[str] = []
    connector_excluded = 0

    for case in cases:
        if not case.gold_sql or not case.gold_sql.strip():
            missing_gold.append(case.case_id)
            continue

        extracted = extract_gold_tables_and_columns(
            case.gold_sql,
            dialect=case.dialect,
            schema=schema,
        )
        if not extracted.tables and not extracted.columns:
            missing_gold.append(case.case_id)
            continue

        bridges = {b.lower() for b in case.connector_tables}
        semantic_pred_tables = {
            t.lower() for t in case.pred_tables if t.lower() not in bridges or t.lower() in extracted.tables
        }
        connector_excluded += len(
            [t for t in case.pred_tables if t.lower() in bridges and t.lower() not in extracted.tables]
        )

        if extracted.tables:
            eval_tbl_count += 1
            t_tp += len(semantic_pred_tables & extracted.tables)
            t_pred += len(semantic_pred_tables)
            t_gold += len(extracted.tables)

        if extracted.columns:
            eval_col_count += 1
            pred_cols = {c.lower() for c in case.pred_columns}
            c_tp += len(pred_cols & extracted.columns)
            c_pred += len(pred_cols)
            c_gold += len(extracted.columns)
        else:
            missing_gold.append(case.case_id)

    tp_p = tp_r = tp_f1 = None
    if eval_tbl_count > 0:
        tp_p, tp_r, tp_f1 = _prf(t_tp, t_pred, t_gold)

    cp = cr = cf1 = None
    if eval_col_count > 0:
        cp, cr, cf1 = _prf(c_tp, c_pred, c_gold)

    return LinkingAudit(
        total_cases=len(cases),
        evaluated_table_cases=eval_tbl_count,
        evaluated_column_cases=eval_col_count,
        missing_gold_cases=tuple(dict.fromkeys(missing_gold)),
        table_precision=tp_p,
        table_recall=tp_r,
        table_f1=tp_f1,
        column_precision=cp,
        column_recall=cr,
        column_f1=cf1,
        connector_excluded_count=connector_excluded,
    )


__all__ = [
    "ColumnLinkingCase",
    "LinkingAudit",
    "audit_column_linking",
]
