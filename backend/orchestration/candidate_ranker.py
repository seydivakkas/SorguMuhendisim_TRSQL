"""Security-gated deterministic reranking across validated SQL candidates (V2/F5.11)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core import Contract, ValidationReport, Verdict
from backend.core.errors import SecurityViolation
from backend.sql_validator import PredicateEvidence, SemanticCheckEvidence


class CandidateScore(Contract):
    """Score record for a candidate SQL; insecure/rejected candidates are ineligible."""

    candidate_index: int = Field(ge=0)
    sql: str = Field(min_length=1)
    eligible: bool
    projection_passed: bool
    predicate_passed: bool
    cost_penalty: float = Field(ge=0.0)
    total_score: float
    selected: bool


class RankedCandidateBundle(Contract):
    """Deterministic winner plus scored ranking list over eligible candidates."""

    winner: CandidateScore
    ranked: tuple[CandidateScore, ...]


def rerank_validated_candidates(
    candidates: Sequence[tuple[ValidationReport, SemanticCheckEvidence, PredicateEvidence, float]],
) -> RankedCandidateBundle:
    """Rank candidates verified by L6; reject selection entirely if zero candidates passed safety."""
    if not candidates:
        raise ValueError("Reranking için en az bir aday gereklidir.")

    scored: list[CandidateScore] = []
    for idx, (report, proj_ev, pred_ev, cost_penalty) in enumerate(candidates):
        eligible = report.verdict is Verdict.APPROVED
        proj_score = 1.0 if proj_ev.passed else 0.0
        pred_score = 1.0 if pred_ev.passed else 0.0
        norm_cost = min(1.0, max(0.0, cost_penalty / 100.0))
        total = round((0.55 * proj_score + 0.35 * pred_score - 0.10 * norm_cost) if eligible else -1.0, 6)
        scored.append(
            CandidateScore(
                candidate_index=idx,
                sql=report.candidate.sql,
                eligible=eligible,
                projection_passed=proj_ev.passed,
                predicate_passed=pred_ev.passed,
                cost_penalty=max(0.0, cost_penalty),
                total_score=total,
                selected=False,
            )
        )

    eligible_pool = [c for c in scored if c.eligible]
    if not eligible_pool:
        raise SecurityViolation("Güvenlik/doğrulama kapısından geçen aday SQL yok; seçim reddedildi.")

    eligible_pool.sort(key=lambda c: (-c.total_score, c.candidate_index, c.sql))
    winner_idx = eligible_pool[0].candidate_index
    final_list = tuple(
        item.model_copy(update={"selected": item.candidate_index == winner_idx})
        for item in sorted(
            scored,
            key=lambda c: (0 if c.eligible else 1, -c.total_score, c.candidate_index, c.sql),
        )
    )
    winner = next(item for item in final_list if item.selected)
    return RankedCandidateBundle(winner=winner, ranked=final_list)


__all__ = [
    "CandidateScore",
    "RankedCandidateBundle",
    "rerank_validated_candidates",
]
