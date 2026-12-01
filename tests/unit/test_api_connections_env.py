"""``create_default_app`` binds connection IDs to real adapters and fails closed otherwise."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.api import create_default_app
from backend.auth import hash_token
from backend.core.errors import ConfigError
from backend.orchestration import parse_connections_env
from tests.conftest import FIXTURES

BEARER = "trsql-env-bearer-01"
AUTH = {"Authorization": f"Bearer {BEARER}"}
QUESTION = "kaç bayi var"


def _db(tmp_path: Path, name: str) -> Path:
    path = tmp_path / f"{name}.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript((FIXTURES / "demo_schema.sql").read_text(encoding="utf-8"))
    conn.commit()
    conn.close()
    return path


@pytest.fixture
def base_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    policies = tmp_path / "policies"
    policies.mkdir()
    (policies / "analyst.toml").write_text(
        'role = "analyst"\nallowed_tables = ["dealers", "sales"]\nmax_rows = 100\n',
        encoding="utf-8",
    )
    tokens = tmp_path / "tokens.txt"
    tokens.write_text(f"{hash_token(BEARER)}:u-1:analyst:t-demo\n", encoding="utf-8")
    monkeypatch.setenv("TRSQL_ENV", "test")
    monkeypatch.setenv("TRSQL_MODEL_ADAPTER", "fake")
    monkeypatch.setenv("TRSQL_POLICIES_DIR", str(policies))
    monkeypatch.setenv("TRSQL_TOKENS_FILE", str(tokens))
    for var in (
        "TRSQL_CONNECTIONS",
        "TRSQL_CONNECTION_ID",
        "TRSQL_CONNECTION_OWNERS",
        "TRSQL_REQUIRE_APPROVAL",
    ):
        monkeypatch.delenv(var, raising=False)
    return tmp_path


def test_several_owned_ids_with_one_database_fail_closed(
    base_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(_db(base_env, "one")))
    monkeypatch.setenv("TRSQL_CONNECTION_OWNERS", "sales=t-demo;hr=t-demo")
    with pytest.raises(ConfigError, match="TRSQL_CONNECTION_ID"):
        create_default_app()


def test_single_database_serves_only_its_bound_id(base_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(_db(base_env, "one")))
    monkeypatch.setenv("TRSQL_CONNECTION_OWNERS", "sales=t-demo;hr=t-demo")
    monkeypatch.setenv("TRSQL_CONNECTION_ID", "sales")
    client = TestClient(create_default_app())
    ok = client.post("/v1/plan", json={"question": QUESTION, "connection_id": "sales"}, headers=AUTH)
    assert ok.status_code == 200, ok.text
    other = client.post("/v1/plan", json={"question": QUESTION, "connection_id": "hr"}, headers=AUTH)
    assert other.status_code == 403


def test_connections_env_builds_one_pipeline_per_database(
    base_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = json.dumps(
        {
            "sales": {"dialect": "sqlite", "sqlite_path": str(_db(base_env, "sales"))},
            "archive": {"dialect": "sqlite", "sqlite_path": str(_db(base_env, "archive"))},
        }
    )
    monkeypatch.setenv("TRSQL_CONNECTIONS", spec)
    monkeypatch.setenv("TRSQL_CONNECTION_OWNERS", "sales=t-demo;archive=t-demo;ghost=t-demo")
    client = TestClient(create_default_app())
    for conn in ("sales", "archive"):
        resp = client.post("/v1/plan", json={"question": QUESTION, "connection_id": conn}, headers=AUTH)
        assert resp.status_code == 200, (conn, resp.text)
    ghost = client.post("/v1/plan", json={"question": QUESTION, "connection_id": "ghost"}, headers=AUTH)
    assert ghost.status_code == 403


def test_require_approval_env_closes_direct_query(base_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(_db(base_env, "one")))
    monkeypatch.setenv("TRSQL_REQUIRE_APPROVAL", "true")
    client = TestClient(create_default_app())
    resp = client.post("/v1/query", json={"question": QUESTION, "connection_id": "demo"}, headers=AUTH)
    assert resp.status_code == 403


def test_dev_app_mounts_governance_and_feedback(base_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRSQL_DB_DIALECT", "sqlite")
    monkeypatch.setenv("TRSQL_SQLITE_PATH", str(_db(base_env, "one")))
    client = TestClient(create_default_app())
    assert client.get("/v1/governance/approvals", headers=AUTH).status_code == 200
    assert client.get("/v1/feedback", headers=AUTH).status_code == 200


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "[]",
        '{"bad id!": {"dialect": "sqlite", "sqlite_path": "x"}}',
        '{"a": {"dialect": "postgres"}}',
        '{"a": {"dialect": "postgres", "dsn": "postgresql://u:p@h/db"}}',
    ],
)
def test_parse_connections_env_rejects_invalid_specs(raw: str) -> None:
    with pytest.raises(ConfigError):
        parse_connections_env(raw)
