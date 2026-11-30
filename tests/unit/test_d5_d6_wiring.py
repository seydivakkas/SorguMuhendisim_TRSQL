"""Unit tests for D5 fail-closed propagation and D6 GBNF grammar forwarding."""

from __future__ import annotations

from pathlib import Path

from backend.core.config import RoutingSettings, Settings
from backend.core.contracts import (
    Dialect,
    GenerationParams,
    OutcomeStatus,
    PromptBundle,
    QueryRequest,
    ReasoningMode,
)
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.model_engine import FakeModelAdapter
from backend.observability import InMemoryAuditSink
from backend.orchestration import build_hybrid_pipeline
from backend.prompt_engine import build_gbnf_grammar_for_mode
from backend.sql_generator import SQLGenerator
from benchmarks.stages import apply_profile_to_settings, resolve_stage_profile
from tests.conftest import LOCATIONS, NLP_LEXICON, SCHEMA_LEXICON, TODAY


class _GrammarAwareModel(FakeModelAdapter):
    def __init__(self, responses: list[str]) -> None:
        super().__init__(responses)
        self.grammars: list[str | None] = []

    def generate(
        self,
        prompt: PromptBundle,
        params: GenerationParams,
        *,
        grammar: str | None = None,
    ) -> str:
        self.grammars.append(grammar)
        return super().generate(prompt, params)


def test_apply_profile_propagates_fail_closed_and_grammar_constrained() -> None:
    base = Settings()
    d4_settings = apply_profile_to_settings(base, resolve_stage_profile("D4"))
    assert d4_settings.validation.fail_closed_input_guard is False
    assert d4_settings.routing.grammar_constrained is False

    d5_settings = apply_profile_to_settings(base, resolve_stage_profile("D5"))
    assert d5_settings.validation.fail_closed_input_guard is True
    assert d5_settings.routing.enabled is False

    d6_gbnf_settings = apply_profile_to_settings(
        base,
        resolve_stage_profile("D6", {"grammar_constrained": True, "vote_candidates": 2}),
    )
    assert d6_gbnf_settings.validation.fail_closed_input_guard is True
    assert d6_gbnf_settings.routing.enabled is True
    assert d6_gbnf_settings.routing.vote_candidates == 2
    assert d6_gbnf_settings.routing.grammar_constrained is True


def test_sql_generator_and_pipeline_forward_gbnf_only_when_enabled(
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: object,
    tmp_path: Path,
) -> None:
    del tmp_path
    from backend.core.contracts import AuthContext

    assert isinstance(analyst, AuthContext)
    model = _GrammarAwareModel(["```sql\nSELECT city, COUNT(*) AS n FROM dealers GROUP BY city\n```"])
    gen = SQLGenerator(model)
    cand = gen.generate(
        PromptBundle(template_id="mschema_v1", system="s", user="u"),
        Dialect.SQLITE,
        1,
        grammar='root ::= "SELECT 1"',
    )
    assert cand.sql == "SELECT city, COUNT(*) AS n FROM dealers GROUP BY city"
    assert model.grammars[-1] == 'root ::= "SELECT 1"'

    pipe_model = _GrammarAwareModel(
        [
            "<think>Bayi sayısı lazım</think>\n```sql\nSELECT COUNT(*) AS n FROM dealers\n```",
        ]
    )
    pipe = build_hybrid_pipeline(
        settings=Settings(
            routing=RoutingSettings(
                enabled=True, thinking_threshold=0.0, vote_candidates=1, grammar_constrained=True
            )
        ),
        database=adapter,
        model=pipe_model,
        knowledge=knowledge,
        nlp_lexicon=NLP_LEXICON,
        schema_lexicon=SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=InMemoryAuditSink(),
        enable_ambiguity=False,
        use_kpi_templates=False,
        today=lambda: TODAY,
    )
    outcome = pipe.run(QueryRequest(question="Kaç bayi var?", connection_id="demo"), analyst)
    assert outcome.status is OutcomeStatus.ANSWERED
    assert pipe_model.grammars[0] is not None
    assert "think-block" in pipe_model.grammars[0]
    assert "```sql" in pipe_model.grammars[0]


def test_gbnf_grammar_includes_cast_and_exists(adapter: SQLiteAdapter) -> None:
    schema = adapter.introspect()
    grammar = build_gbnf_grammar_for_mode(Dialect.SQLITE, ReasoningMode.THINKING, schema=schema, fenced=True)
    assert "cast-expr" in grammar
    assert '"EXISTS"' in grammar
