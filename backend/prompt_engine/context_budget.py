"""Dynamic context budget allocator guaranteeing mandatory rules never truncate (V2/F5.05)."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Literal

from pydantic import Field

from backend.core.contracts import Contract

SectionName = Literal[
    "system",
    "mandatory_rules",
    "schema",
    "question",
    "examples",
    "output_reserve",
]


class BudgetSection(Contract):
    """Single prompt block tracked inside :class:`ContextBudget`."""

    name: SectionName
    tokens: int = Field(ge=0)
    mandatory: bool
    included: bool


class ContextBudget(Contract):
    """Deterministic prompt budget plan inside model ``n_ctx``."""

    n_ctx: int = Field(gt=0)
    output_reserve_tokens: int = Field(ge=0)
    total_prompt_tokens: int = Field(ge=0)
    total_allocated_tokens: int = Field(ge=0)
    abstained: bool
    abstain_reason: str | None = None
    included_examples_count: int = Field(ge=0)
    sections: tuple[BudgetSection, ...]


def _default_token_counter(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def allocate_context_budget(
    *,
    system_prompt: str,
    mandatory_rules: Sequence[str],
    schema_text: str,
    question_text: str,
    optional_examples: Sequence[str] = (),
    n_ctx: int = 5120,
    output_reserve_tokens: int = 512,
    token_counter: Callable[[str], int] | None = None,
) -> ContextBudget:
    """Allocate prompt blocks within ``n_ctx``; abstain instead of cutting mandatory rules."""
    if n_ctx <= 0:
        raise ValueError("n_ctx pozitif olmalıdır.")
    if output_reserve_tokens < 0 or output_reserve_tokens >= n_ctx:
        raise ValueError("output_reserve_tokens 0 ile n_ctx arasında olmalıdır.")

    count = token_counter or _default_token_counter
    rules_joined = "\n".join(mandatory_rules)

    sys_tok = count(system_prompt)
    rules_tok = count(rules_joined) if rules_joined.strip() else 0
    schema_tok = count(schema_text)
    q_tok = count(question_text)

    mandatory_sum = sys_tok + rules_tok + schema_tok + q_tok
    if mandatory_sum + output_reserve_tokens > n_ctx:
        overflow_sections: tuple[BudgetSection, ...] = (
            BudgetSection(name="system", tokens=sys_tok, mandatory=True, included=False),
            BudgetSection(name="mandatory_rules", tokens=rules_tok, mandatory=True, included=False),
            BudgetSection(name="schema", tokens=schema_tok, mandatory=True, included=False),
            BudgetSection(name="question", tokens=q_tok, mandatory=True, included=False),
            BudgetSection(
                name="output_reserve",
                tokens=output_reserve_tokens,
                mandatory=True,
                included=False,
            ),
        )
        return ContextBudget(
            n_ctx=n_ctx,
            output_reserve_tokens=output_reserve_tokens,
            total_prompt_tokens=mandatory_sum,
            total_allocated_tokens=mandatory_sum + output_reserve_tokens,
            abstained=True,
            abstain_reason=(
                f"Zorunlu sistem, kural ve şema blokları ({mandatory_sum + output_reserve_tokens} token) "
                f"bağlam penceresini ({n_ctx}) aştığı için kesilmeden vazgeçildi."
            ),
            included_examples_count=0,
            sections=overflow_sections,
        )

    remaining = n_ctx - output_reserve_tokens - mandatory_sum
    ex_tokens_used = 0
    ex_included = 0
    for ex in optional_examples:
        tok = count(ex)
        if tok <= remaining:
            remaining -= tok
            ex_tokens_used += tok
            ex_included += 1

    total_prompt = mandatory_sum + ex_tokens_used
    total_allocated = total_prompt + output_reserve_tokens

    sections = (
        BudgetSection(name="system", tokens=sys_tok, mandatory=True, included=True),
        BudgetSection(name="mandatory_rules", tokens=rules_tok, mandatory=True, included=True),
        BudgetSection(name="schema", tokens=schema_tok, mandatory=True, included=True),
        BudgetSection(name="question", tokens=q_tok, mandatory=True, included=True),
        BudgetSection(name="examples", tokens=ex_tokens_used, mandatory=False, included=ex_included > 0),
        BudgetSection(
            name="output_reserve",
            tokens=output_reserve_tokens,
            mandatory=True,
            included=True,
        ),
    )

    return ContextBudget(
        n_ctx=n_ctx,
        output_reserve_tokens=output_reserve_tokens,
        total_prompt_tokens=total_prompt,
        total_allocated_tokens=total_allocated,
        abstained=False,
        included_examples_count=ex_included,
        sections=sections,
    )


__all__ = [
    "BudgetSection",
    "ContextBudget",
    "allocate_context_budget",
]
