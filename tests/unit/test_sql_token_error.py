from __future__ import annotations

import pytest

from backend.core.config import ExecutionSettings, ValidationSettings
from backend.core.contracts import (
    AuthContext,
    CheckName,
    CheckResult,
    ColumnInfo,
    Dialect,
    SchemaSnapshot,
    Severity,
    SQLCandidate,
    TableInfo,
    ValidationReport,
    Verdict,
)
from backend.core.errors import SecurityViolation
from backend.policy_engine import PolicyEngine
from backend.sql_validator import SQLValidator
from benchmarks.metrics import (
    extract_gold_tables_and_columns,
    has_schema_hallucination,
    has_top_level_order_by,
    is_parseable_sql,
    is_sql_potentially_unsafe,
)


def test_sql_validator_and_metrics_handle_unclosed_backtick_token_error() -> None:
    schema = SchemaSnapshot(
        dialect=Dialect.SQLITE,
        tables=(
            TableInfo(
                name="dealers",
                columns=(ColumnInfo(name="name", data_type="text"),),
            ),
        ),
    )
    auth = AuthContext(user_id="u1", tenant_id="t1", allowed_tables=frozenset({"dealers"}))
    bad_sql = "SELECT `name FROM dealers"
    cand = SQLCandidate(sql=bad_sql, dialect=Dialect.SQLITE, model_id="m", attempt=1)

    report = SQLValidator(ValidationSettings()).validate(cand, schema, auth)
    assert report.verdict is Verdict.REPAIRABLE
    assert report.checks[0].check is CheckName.SYNTAX
    assert report.checks[0].passed is False

    forged = ValidationReport(
        candidate=cand,
        checks=(CheckResult(check=CheckName.SYNTAX, passed=True, severity=Severity.INFO),),
    )
    with pytest.raises(SecurityViolation):
        PolicyEngine(ExecutionSettings()).approve(forged, auth)

    assert is_parseable_sql(bad_sql) is False
    assert has_schema_hallucination(bad_sql, schema) is True
    assert is_sql_potentially_unsafe(bad_sql) is False
    assert has_top_level_order_by(bad_sql) is False
    extracted = extract_gold_tables_and_columns(bad_sql)
    assert extracted.tables == frozenset()
