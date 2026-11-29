from __future__ import annotations

from backend.core.config import ValidationSettings
from backend.core.contracts import (
    AuthContext,
    BusinessRule,
    ColumnInfo,
    Dialect,
    KnowledgeContext,
    SchemaSnapshot,
    SQLCandidate,
    TableInfo,
    Verdict,
)
from backend.sql_validator import SQLValidator


def _erp_mini_schema() -> SchemaSnapshot:
    return SchemaSnapshot(
        dialect=Dialect.SQLITE,
        tables=(
            TableInfo(
                name="musteriler",
                columns=(
                    ColumnInfo(name="musteri_id", data_type="INTEGER", is_primary_key=True),
                    ColumnInfo(name="sehir", data_type="TEXT"),
                    ColumnInfo(name="aktif", data_type="INTEGER"),
                    ColumnInfo(name="son_alisveris_tarihi", data_type="TEXT"),
                ),
            ),
        ),
    )


def test_knowledge_rule_not_forced_when_term_absent_from_question() -> None:
    schema = _erp_mini_schema()
    validator = SQLValidator(ValidationSettings())
    auth = AuthContext(
        user_id="u1",
        tenant_id="t1",
        roles=("analyst",),
        allowed_tables=frozenset({"musteriler"}),
    )
    active_rule = BusinessRule(
        rule_id="ENT-R004",
        term="aktif müşteri",
        definition="aktif = 1 olan müşteriler",
        sql_fragment="musteriler.aktif = 1",
        source="test",
        approved=True,
    )
    knowledge = KnowledgeContext(rules=(active_rule,))

    plain_report = validator.validate(
        SQLCandidate(
            sql="SELECT COUNT(*) FROM musteriler WHERE sehir = 'Iğdır'",
            dialect=Dialect.SQLITE,
            model_id="test",
            attempt=1,
        ),
        schema,
        auth,
        knowledge=knowledge,
        question="Iğdır şehrinde kaç tane müşteri kayıtlıdır?",
    )
    assert plain_report.verdict is Verdict.APPROVED, plain_report.failures

    enforced_bad = validator.validate(
        SQLCandidate(
            sql="SELECT COUNT(*) FROM musteriler", dialect=Dialect.SQLITE, model_id="test", attempt=1
        ),
        schema,
        auth,
        knowledge=knowledge,
        question="Aktif müşteri sayısı kaçtır?",
    )
    assert enforced_bad.verdict is Verdict.REPAIRABLE

    enforced_good = validator.validate(
        SQLCandidate(
            sql="SELECT COUNT(*) FROM musteriler WHERE aktif = 1",
            dialect=Dialect.SQLITE,
            model_id="test",
            attempt=1,
        ),
        schema,
        auth,
        knowledge=knowledge,
        question="Aktif müşteri sayısı kaçtır?",
    )
    assert enforced_good.verdict is Verdict.APPROVED, enforced_good.failures
