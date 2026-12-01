"""Schema linking threshold sweep and macro/micro evaluation without holdout leakage (V2/F1.10)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.splits import SplitLeakageError, SplitRole


class LinkingGoldCase(BaseModel):
    """Gold linking example separating semantic tables, connector/bridge tables, and columns."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(min_length=1)
    split: SplitRole
    gold_semantic_tables: tuple[str, ...]
    gold_connector_tables: tuple[str, ...] = ()
    gold_columns: tuple[str, ...] = ()
    candidate_table_scores: dict[str, float]
    candidate_connector_tables: tuple[str, ...] = ()
    candidate_column_scores: dict[str, float] = Field(default_factory=dict)


class ThresholdSweepPoint(BaseModel):
    """Macro/micro Precision, Recall, F1 summary at one linking threshold."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float = Field(ge=0.0, le=1.0)
    semantic_table_precision: float = Field(ge=0.0, le=1.0)
    semantic_table_recall: float = Field(ge=0.0, le=1.0)
    semantic_table_f1: float = Field(ge=0.0, le=1.0)
    connector_table_f1: float | None = None
    column_micro_precision: float | None = None
    column_micro_recall: float | None = None
    column_micro_f1: float | None = None
    macro_f1: float = Field(ge=0.0, le=1.0)


class LinkingEvaluation(BaseModel):
    """Leakage-free dev threshold sweep result applied verbatim to evaluation split."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tuning_split: SplitRole
    evaluation_split: SplitRole
    selected_threshold: float = Field(ge=0.0, le=1.0)
    sweep_points: tuple[ThresholdSweepPoint, ...]
    tuned_metrics: ThresholdSweepPoint
    evaluated_metrics: ThresholdSweepPoint
    unlabelled_cases: int = Field(ge=0)


def compute_prf1(
    predicted: frozenset[str],
    gold: frozenset[str],
) -> tuple[float, float, float] | None:
    """Compute exact (precision, recall, f1); returns None when ``gold`` is empty (unlabelled)."""
    if not gold:
        return None
    if not predicted:
        return 0.0, 0.0, 0.0
    tp = len(predicted & gold)
    precision = tp / len(predicted)
    recall = tp / len(gold)
    if precision + recall == 0.0:
        return 0.0, 0.0, 0.0
    f1 = (2.0 * precision * recall) / (precision + recall)
    return precision, recall, f1


def evaluate_linking_cases(
    cases: Sequence[LinkingGoldCase],
    *,
    threshold: float,
) -> tuple[ThresholdSweepPoint, int]:
    """Evaluate cases at ``threshold`` keeping semantic and connector tables strictly separate."""
    if not cases:
        raise ValueError("Değerlendirme için en az bir gold örnek gereklidir.")

    sem_p_sum = 0.0
    sem_r_sum = 0.0
    sem_f1_sum = 0.0
    sem_count = 0

    conn_tp = 0
    conn_pred = 0
    conn_gold = 0

    col_tp = 0
    col_pred = 0
    col_gold = 0
    unlabelled = 0

    for case in cases:
        pred_sem = frozenset(
            tbl.lower() for tbl, score in case.candidate_table_scores.items() if score >= threshold
        )
        gold_sem = frozenset(t.lower() for t in case.gold_semantic_tables)
        prf = compute_prf1(pred_sem, gold_sem)
        if prf is None:
            unlabelled += 1
        else:
            p, r, f1 = prf
            sem_p_sum += p
            sem_r_sum += r
            sem_f1_sum += f1
            sem_count += 1

        gold_conn = frozenset(t.lower() for t in case.gold_connector_tables)
        if gold_conn:
            pred_conn = frozenset(t.lower() for t in case.candidate_connector_tables)
            conn_tp += len(pred_conn & gold_conn)
            conn_pred += len(pred_conn)
            conn_gold += len(gold_conn)

        gold_cols = frozenset(c.lower() for c in case.gold_columns)
        if gold_cols:
            pred_cols = frozenset(
                col.lower() for col, sc in case.candidate_column_scores.items() if sc >= threshold
            )
            col_tp += len(pred_cols & gold_cols)
            col_pred += len(pred_cols)
            col_gold += len(gold_cols)

    if sem_count == 0:
        raise ValueError("Etiketli semantic table örneği bulunamadı.")

    sem_p = round(sem_p_sum / sem_count, 6)
    sem_r = round(sem_r_sum / sem_count, 6)
    sem_f1 = round(sem_f1_sum / sem_count, 6)

    conn_f1: float | None = None
    if conn_gold > 0:
        cp = conn_tp / conn_pred if conn_pred else 0.0
        cr = conn_tp / conn_gold
        conn_f1 = round((2 * cp * cr / (cp + cr)) if (cp + cr) else 0.0, 6)

    col_p: float | None = None
    col_r: float | None = None
    col_f1: float | None = None
    if col_gold > 0:
        cp_col = col_tp / col_pred if col_pred else 0.0
        cr_col = col_tp / col_gold
        col_p = round(cp_col, 6)
        col_r = round(cr_col, 6)
        col_f1 = round((2 * cp_col * cr_col / (cp_col + cr_col)) if (cp_col + cr_col) else 0.0, 6)

    macro_parts = [sem_f1]
    if col_f1 is not None:
        macro_parts.append(col_f1)
    macro = round(sum(macro_parts) / len(macro_parts), 6)

    return (
        ThresholdSweepPoint(
            threshold=threshold,
            semantic_table_precision=sem_p,
            semantic_table_recall=sem_r,
            semantic_table_f1=sem_f1,
            connector_table_f1=conn_f1,
            column_micro_precision=col_p,
            column_micro_recall=col_r,
            column_micro_f1=col_f1,
            macro_f1=macro,
        ),
        unlabelled,
    )


def sweep_linking_thresholds(
    cases: Sequence[LinkingGoldCase],
    *,
    thresholds: Sequence[float] = (0.3, 0.5, 0.7, 0.9),
    tuning_split: SplitRole = SplitRole.DEV,
    evaluation_split: SplitRole = SplitRole.HOLDOUT,
) -> LinkingEvaluation:
    """Tune linking threshold strictly on ``tuning_split`` (never HOLDOUT) and evaluate once."""
    if tuning_split is SplitRole.HOLDOUT:
        raise SplitLeakageError("Holdout etiketlerine göre linking eşiği seçilemez!")
    if tuning_split == evaluation_split:
        raise SplitLeakageError("Ayarlama (tuning) ve değerlendirme split'leri ayrık olmalıdır.")

    tune_cases = [c for c in cases if c.split is tuning_split]
    eval_cases = [c for c in cases if c.split is evaluation_split]
    if not tune_cases or not eval_cases:
        raise ValueError("Hem tuning_split hem evaluation_split için örnekler gereklidir.")

    sweep_points: list[ThresholdSweepPoint] = []
    for th in thresholds:
        pt, _ = evaluate_linking_cases(tune_cases, threshold=float(th))
        sweep_points.append(pt)

    best_point = max(sweep_points, key=lambda p: (p.macro_f1, p.semantic_table_f1, -p.threshold))
    eval_point, unlabelled = evaluate_linking_cases(eval_cases, threshold=best_point.threshold)

    return LinkingEvaluation(
        tuning_split=tuning_split,
        evaluation_split=evaluation_split,
        selected_threshold=best_point.threshold,
        sweep_points=tuple(sweep_points),
        tuned_metrics=best_point,
        evaluated_metrics=eval_point,
        unlabelled_cases=unlabelled,
    )


__all__ = [
    "LinkingEvaluation",
    "LinkingGoldCase",
    "ThresholdSweepPoint",
    "compute_prf1",
    "evaluate_linking_cases",
    "sweep_linking_thresholds",
]
