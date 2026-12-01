"""P0 API binding regressions found during the TRSQL 2.0 UI integration review.

* An approved plan must execute byte-for-byte the SQL the server committed,
  with zero model calls after approval (ADR-0024 / V2-F8.10).
* The client never supplies the SQL or scope hash it wants approved.
* ``connection_id`` must resolve to the real database adapter; unknown IDs fail closed.
* Global security counters are not readable by analysts.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.auth import StaticAuthProvider
from backend.core.contracts import ApprovedQuery, AuthContext, ExecutionResult
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from tests.conftest import FIXTURES
from tests.unit.test_api import GOOD_SQL, _build_pipeline

pytestmark = pytest.mark.security

QUESTION = "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?"
OTHER_SQL = "```sql\nSELECT COUNT(*) AS n FROM dealers\n```"
AUTH = {"Authorization": "Bearer tok-a"}


class CountingAdapter(SQLiteAdapter):
    """SQLite adapter that records every SQL string reaching L7."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.executed: list[str] = []

    def execute(self, query: ApprovedQuery) -> ExecutionResult:
        self.executed.append(query.sql)
        return super().execute(query)


def _make_db(tmp_path: Path, name: str, dealer_suffix: str | None = None) -> Path:
    path = tmp_path / f"{name}.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript((FIXTURES / "demo_schema.sql").read_text(encoding="utf-8"))
    if dealer_suffix is not None:
        conn.execute("UPDATE dealers SET name = name || ?", (dealer_suffix,))
    conn.commit()
    conn.close()
    return path


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture
def counting_adapter(db_path: Path) -> CountingAdapter:
    return CountingAdapter(db_path)


def _client(
    adapter: SQLiteAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
    *,
    responses: list[str] | None = None,
    tokens: dict[str, AuthContext] | None = None,
    **kwargs: object,
) -> tuple[TestClient, list[str]]:
    pipeline, model = _build_pipeline(adapter, knowledge, responses=responses)
    app = create_app(
        pipeline,
        StaticAuthProvider(tokens or {"tok-a": analyst}),
        connection_owners={"demo": "t-demo"},
        **kwargs,  # type: ignore[arg-type]
    )
    return TestClient(app), model.prompts


def _commit(client: TestClient, headers: dict[str, str] = AUTH) -> dict[str, object]:
    resp = client.post(
        "/v1/plan/commit",
        json={"question": QUESTION, "connection_id": "demo"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body: dict[str, object] = resp.json()
    return body


def test_commit_returns_server_owned_sql_without_executing(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    client, prompts = _client(counting_adapter, knowledge, analyst)
    body = _commit(client)
    assert body["status"] == "answered"
    sql = body["sql"]
    assert isinstance(sql, str) and sql
    assert body["sql_sha256"] == _sha(sql)
    assert isinstance(body["token_id"], str)
    assert len(str(body["scope_hash"])) == 64
    # Planning may call the model, but nothing reaches L7 before human approval.
    assert counting_adapter.executed == []
    assert len(prompts) >= 1


def test_commit_rejects_client_supplied_sql_and_scope(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    client, _ = _client(counting_adapter, knowledge, analyst)
    resp = client.post(
        "/v1/plan/commit",
        json={
            "question": QUESTION,
            "connection_id": "demo",
            "sql": "SELECT name FROM dealers",
            "scope_hash": "a" * 64,
        },
        headers=AUTH,
    )
    assert resp.status_code == 422
    assert counting_adapter.executed == []


def test_approved_execution_runs_exactly_the_committed_sql(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    # The model would answer differently on a second call: approval must not regenerate.
    client, prompts = _client(
        counting_adapter, knowledge, analyst, responses=[GOOD_SQL, OTHER_SQL, OTHER_SQL]
    )
    committed = _commit(client)
    prompts_after_commit = len(prompts)

    resp = client.post(
        "/v1/query/approved",
        json={
            "token_id": committed["token_id"],
            "connection_id": "demo",
            "expected_sql_sha256": committed["sql_sha256"],
        },
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["status"] == "answered"
    assert out["report"]["sql"] == committed["sql"]
    assert counting_adapter.executed == [committed["sql"]]
    assert len(prompts) == prompts_after_commit


def test_approval_replay_and_tampered_hash_never_reach_l7_twice(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    client, _ = _client(counting_adapter, knowledge, analyst)
    committed = _commit(client)

    tampered = client.post(
        "/v1/query/approved",
        json={"token_id": committed["token_id"], "connection_id": "demo", "expected_sql_sha256": "b" * 64},
        headers=AUTH,
    )
    assert tampered.status_code == 403
    assert counting_adapter.executed == []

    committed = _commit(client)
    body = {"token_id": committed["token_id"], "connection_id": "demo"}
    first = client.post("/v1/query/approved", json=body, headers=AUTH)
    second = client.post("/v1/query/approved", json=body, headers=AUTH)
    assert first.status_code == 200
    assert second.status_code == 403
    assert len(counting_adapter.executed) == 1


def test_approval_is_bound_to_user_connection_and_policy(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    other_user = analyst.model_copy(update={"user_id": "u-other"})
    narrowed = analyst.model_copy(update={"max_rows": 5})
    client, _ = _client(
        counting_adapter,
        knowledge,
        analyst,
        tokens={"tok-a": analyst, "tok-o": other_user, "tok-n": narrowed},
    )
    committed = _commit(client)
    body = {"token_id": committed["token_id"], "connection_id": "demo"}

    assert (
        client.post("/v1/query/approved", json=body, headers={"Authorization": "Bearer tok-o"}).status_code
        == 403
    )
    assert (
        client.post("/v1/query/approved", json=body, headers={"Authorization": "Bearer tok-n"}).status_code
        == 403
    )
    assert counting_adapter.executed == []


def test_require_approval_mode_closes_direct_query(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    client, _ = _client(counting_adapter, knowledge, analyst, require_approval=True)
    resp = client.post("/v1/query", json={"question": QUESTION, "connection_id": "demo"}, headers=AUTH)
    assert resp.status_code == 403
    assert counting_adapter.executed == []
    # The approved path stays available.
    committed = _commit(client)
    ok = client.post(
        "/v1/query/approved",
        json={"token_id": committed["token_id"], "connection_id": "demo"},
        headers=AUTH,
    )
    assert ok.status_code == 200


def test_connection_id_routes_to_the_matching_database(
    tmp_path: Path,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    adapter_a = CountingAdapter(_make_db(tmp_path, "a", " [A]"))
    adapter_b = CountingAdapter(_make_db(tmp_path, "b", " [B]"))
    pipe_a, _ = _build_pipeline(adapter_a, knowledge, responses=[GOOD_SQL] * 3)
    pipe_b, _ = _build_pipeline(adapter_b, knowledge, responses=[GOOD_SQL] * 3)
    app = create_app(
        pipe_a,
        StaticAuthProvider({"tok-a": analyst}),
        connection_owners={"conn_a": "t-demo", "conn_b": "t-demo", "conn_c": "t-demo"},
        pipelines={"conn_a": pipe_a, "conn_b": pipe_b},
    )
    client = TestClient(app)

    def names(connection_id: str) -> set[str]:
        resp = client.post(
            "/v1/query", json={"question": QUESTION, "connection_id": connection_id}, headers=AUTH
        )
        assert resp.status_code == 200, resp.text
        report = resp.json()["report"]
        idx = report["columns"].index("name")
        return {str(row[idx]) for row in report["rows"]}

    names_a = names("conn_a")
    names_b = names("conn_b")
    assert names_a and all(n.endswith("[A]") for n in names_a)
    assert names_b and all(n.endswith("[B]") for n in names_b)
    assert len(adapter_a.executed) == 1 and len(adapter_b.executed) == 1

    # Owned but not configured -> fail closed, never fall back to another database.
    unknown = client.post("/v1/query", json={"question": QUESTION, "connection_id": "conn_c"}, headers=AUTH)
    assert unknown.status_code == 403
    assert len(adapter_a.executed) == 1 and len(adapter_b.executed) == 1


def test_single_pipeline_bound_connection_rejects_other_ids(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    pipeline, _ = _build_pipeline(counting_adapter, knowledge)
    app = create_app(
        pipeline,
        StaticAuthProvider({"tok-a": analyst}),
        connection_owners={"demo": "t-demo", "other_db": "t-demo"},
        bound_connection_ids=frozenset({"demo"}),
    )
    client = TestClient(app)
    for path in ("/v1/plan", "/v1/query"):
        resp = client.post(path, json={"question": QUESTION, "connection_id": "other_db"}, headers=AUTH)
        assert resp.status_code == 403, path
    assert counting_adapter.executed == []


def test_global_metrics_require_admin_or_operator(
    counting_adapter: CountingAdapter,
    knowledge: InMemoryKnowledgeBase,
    analyst: AuthContext,
) -> None:
    from backend.observability import MetricsCollector

    admin = analyst.model_copy(update={"user_id": "u-admin", "roles": frozenset({"admin"})})
    client, _ = _client(
        counting_adapter,
        knowledge,
        analyst,
        tokens={"tok-a": analyst, "tok-adm": admin},
        metrics=MetricsCollector(),
    )
    assert client.get("/metrics", headers=AUTH).status_code == 403
    assert client.get("/metrics", headers={"Authorization": "Bearer tok-adm"}).status_code == 200
