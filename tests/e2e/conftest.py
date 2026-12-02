"""Shared opaque-box HTTP E2E test harness and synthetic multi-tenant fixtures."""

from __future__ import annotations

import inspect
import socket
import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import (
    ComponentHealth,
    ComponentStatus,
    RateLimiter,
    ReadinessProbe,
    create_app,
)
from backend.auth import HashedTokenAuthProvider, StaticAuthProvider, hash_token
from backend.core import (
    ApprovedQuery,
    AuthContext,
    AuthSettings,
    BusinessRule,
    ConnectionDescriptor,
    DeploymentMode,
    Dialect,
    ExecutionResult,
    GenerationParams,
    MentionKind,
    MetricDefinition,
    PromptBundle,
    RetrySettings,
    SchemaSnapshot,
    Settings,
    ValidationSettings,
)
from backend.database_adapters import SQLiteAdapter
from backend.knowledge_base import InMemoryKnowledgeBase
from backend.model_engine import FakeModelAdapter
from backend.observability import InMemoryAuditSink, MetricsCollector
from backend.orchestration import (
    ConnectionRegistry,
    ExecutionApprovalStore,
    Pipeline,
    build_hybrid_pipeline,
)
from tests.conftest import LOCATIONS, NLP_LEXICON, SCHEMA_LEXICON

TODAY_E2E = date(2026, 12, 1)

SENTINEL_ALPHA = "SENTINEL_ALPHA_9001"
SENTINEL_BETA = "SENTINEL_BETA_8002"

ALPHA_GOOD_SQL = """```sql
SELECT d.name, SUM(s.total_amount - s.return_amount) AS net_sales
FROM dealers d JOIN sales s ON s.dealer_id = d.dealer_id
WHERE s.status <> 'cancelled'
GROUP BY d.name ORDER BY net_sales DESC LIMIT 10
```"""

ALPHA_DIRECT_SQL = (
    "SELECT d.name, SUM(s.total_amount - s.return_amount) AS net_sales "
    "FROM dealers d JOIN sales s ON s.dealer_id = d.dealer_id "
    "WHERE s.status <> 'cancelled' "
    "GROUP BY d.name ORDER BY net_sales DESC"
)

BETA_GOOD_SQL = """```sql
SELECT c.name, SUM(o.amount) AS total_orders
FROM customers c
JOIN orders o ON o.tenant_code = c.tenant_code AND o.customer_id = c.customer_id
GROUP BY c.name ORDER BY total_orders DESC LIMIT 10
```"""

FORBIDDEN_SALARIES_SQL = "SELECT employee_id, amount FROM salaries"
FORBIDDEN_TAX_SQL = "SELECT dealer_id, name, tax_number FROM dealers"


def pytest_configure(config: pytest.Config) -> None:
    """Dynamically register the ``e2e`` marker without modifying ``pyproject.toml``."""
    config.addinivalue_line(
        "markers",
        "e2e: opaque-box end-to-end API workflow tests (Tiers 1-4)",
    )


def make_synthetic_bearer(actor_key: str) -> str:
    """Generate a deterministic non-secret synthetic test bearer string."""
    return f"trsql-e2e-{actor_key}-synthetic-01"


def auth_headers(bearer_value: str) -> dict[str, str]:
    """Build standard HTTP Authorization header."""
    return {"Authorization": f"Bearer {bearer_value}"}


E2E_NLP_LEXICON: dict[str, MentionKind] = {
    **NLP_LEXICON,
    "müşteri": MentionKind.ENTITY,
    "sipariş": MentionKind.METRIC,
}
E2E_SCHEMA_LEXICON: dict[str, str] = {
    **SCHEMA_LEXICON,
    "müşteri": "customers",
    "sipariş": "orders",
}


class SchemaRoutingFakeModel(FakeModelAdapter):
    """FakeModelAdapter that routes between Alpha (dealers/sales) and Beta (customers/orders)."""

    def generate(self, prompt: PromptBundle, params: GenerationParams) -> str:
        self.prompts.append(prompt)
        self.params.append(params)
        text = f"{prompt.system}\n{prompt.user}".lower()
        if "customers" in text and "orders" in text:
            return BETA_GOOD_SQL
        return ALPHA_GOOD_SQL


class SpyDatabaseAdapter:
    """Read-only DatabaseAdapter wrapper counting L7 execute calls without touching backend/."""

    def __init__(self, inner: SQLiteAdapter) -> None:
        self._inner = inner
        self.execute_calls: int = 0
        self.executed_sqls: list[str] = []

    @property
    def dialect(self) -> Dialect:
        return self._inner.dialect

    def introspect(self) -> SchemaSnapshot:
        return self._inner.introspect()

    def execute(self, query: ApprovedQuery) -> ExecutionResult:
        self.execute_calls += 1
        self.executed_sqls.append(query.sql)
        return self._inner.execute(query)

    def sample_values(
        self,
        schema: SchemaSnapshot | None = None,
        *,
        max_per_column: int = 3,
    ) -> dict[str, tuple[object, ...]]:
        return self._inner.sample_values(schema, max_per_column=max_per_column)


def create_alpha_sqlite(path: Path) -> Path:
    """Create synthetic Tenant Alpha SQLite DB with sentinel row, denied table/col, and FK."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(
        f"""
        PRAGMA foreign_keys = ON;
        CREATE TABLE salaries (
          employee_id INTEGER PRIMARY KEY,
          amount REAL NOT NULL
        );
        CREATE TABLE dealers (
          dealer_id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          city TEXT NOT NULL,
          tax_number TEXT
        );
        CREATE TABLE sales (
          sale_id INTEGER PRIMARY KEY,
          dealer_id INTEGER NOT NULL REFERENCES dealers(dealer_id),
          approved_by_emp_id INTEGER REFERENCES salaries(employee_id),
          sale_date TEXT NOT NULL,
          total_amount REAL NOT NULL,
          return_amount REAL NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'completed'
        );
        CREATE TABLE campaigns (
          campaign_id INTEGER PRIMARY KEY,
          label TEXT NOT NULL,
          budget REAL NOT NULL
        );
        INSERT INTO salaries VALUES (1, 50000.0);
        INSERT INTO dealers VALUES
          (1, 'Bayi A', 'Trabzon', '1111111111'),
          (2, 'Bayi B', 'Trabzon', '2222222222'),
          (3, 'Bayi C', 'Trabzon', '3333333333'),
          (4, 'Bayi D', 'Rize', '4444444444'),
          (9001, '{SENTINEL_ALPHA}', 'Trabzon', '9001900190');
        INSERT INTO sales (dealer_id, approved_by_emp_id, sale_date, total_amount, return_amount, status)
        VALUES
          (1, 1, '2026-11-05', 1000000.0, 0.0, 'completed'),
          (1, 1, '2026-11-20', 250000.0, 0.0, 'completed'),
          (2, 1, '2026-11-11', 980000.0, 0.0, 'completed'),
          (3, 1, '2026-11-15', 820000.0, 0.0, 'completed'),
          (4, 1, '2026-11-09', 999999.0, 0.0, 'completed'),
          (9001, 1, '2026-11-22', 777000.0, 0.0, 'completed'),
          (2, 1, '2026-11-12', 100000.0, 0.0, 'cancelled');
        INSERT INTO campaigns VALUES
          (1, '=CMD()|calc', 100.5),
          (2, '+SUM(1,1)', 200.0),
          (3, '-1+2', 300.0),
          (4, '@HYPERLINK("http://x")', 400.0);
        """
    )
    conn.commit()
    conn.close()
    return path


def create_beta_sqlite(path: Path) -> Path:
    """Create synthetic Tenant Beta SQLite DB with composite PK/FK and sentinel row."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(
        f"""
        PRAGMA foreign_keys = ON;
        CREATE TABLE internal_payroll (
          payroll_id INTEGER PRIMARY KEY,
          gross_pay REAL NOT NULL
        );
        CREATE TABLE customers (
          tenant_code TEXT NOT NULL,
          customer_id INTEGER NOT NULL,
          name TEXT NOT NULL,
          segment TEXT NOT NULL,
          secret_note TEXT,
          PRIMARY KEY (tenant_code, customer_id)
        );
        CREATE TABLE orders (
          tenant_code TEXT NOT NULL,
          order_id INTEGER NOT NULL,
          customer_id INTEGER NOT NULL,
          order_date TEXT NOT NULL,
          amount REAL NOT NULL,
          PRIMARY KEY (tenant_code, order_id),
          FOREIGN KEY (tenant_code, customer_id)
            REFERENCES customers(tenant_code, customer_id)
        );
        INSERT INTO internal_payroll VALUES (1, 99999.0);
        INSERT INTO customers VALUES
          ('BETA', 8002, '{SENTINEL_BETA}', 'enterprise', 'BETA_SECRET_NOTE_01'),
          ('BETA', 8003, 'Kurumsal Musteri B', 'midmarket', 'BETA_SECRET_NOTE_02');
        INSERT INTO orders VALUES
          ('BETA', 1, 8002, '2026-11-10', 125000.0),
          ('BETA', 2, 8003, '2026-11-12', 64000.0);
        """
    )
    conn.commit()
    conn.close()
    return path


def build_default_actors() -> dict[str, AuthContext]:
    """Construct synthetic multi-role actors across Tenant Alpha and Tenant Beta."""
    return {
        "admin_a": AuthContext(
            user_id="u-admin-a",
            tenant_id="t-alpha",
            roles=frozenset({"admin"}),
            allowed_tables=frozenset({"dealers", "sales", "campaigns", "salaries"}),
            denied_columns=frozenset(),
            max_rows=1000,
        ),
        "operator_a": AuthContext(
            user_id="u-operator-a",
            tenant_id="t-alpha",
            roles=frozenset({"operator"}),
            allowed_tables=frozenset({"dealers", "sales", "campaigns"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=500,
        ),
        "steward_a": AuthContext(
            user_id="u-steward-a",
            tenant_id="t-alpha",
            roles=frozenset({"steward"}),
            allowed_tables=frozenset({"dealers", "sales", "campaigns"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=500,
        ),
        "analyst_a": AuthContext(
            user_id="u-analyst-a",
            tenant_id="t-alpha",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers", "sales", "campaigns"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        ),
        "analyst_a2": AuthContext(
            user_id="u-analyst-a2",
            tenant_id="t-alpha",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"dealers", "sales", "campaigns"}),
            denied_columns=frozenset({"dealers.tax_number"}),
            max_rows=100,
        ),
        "analyst_b": AuthContext(
            user_id="u-analyst-b",
            tenant_id="t-beta",
            roles=frozenset({"analyst"}),
            allowed_tables=frozenset({"customers", "orders"}),
            denied_columns=frozenset({"customers.secret_note"}),
            max_rows=100,
        ),
        "admin_b": AuthContext(
            user_id="u-admin-b",
            tenant_id="t-beta",
            roles=frozenset({"admin"}),
            allowed_tables=frozenset({"customers", "orders", "internal_payroll"}),
            denied_columns=frozenset(),
            max_rows=1000,
        ),
    }


def build_knowledge_base() -> InMemoryKnowledgeBase:
    """Create a synthetic knowledge base with approved and unapproved rules + metrics."""
    return InMemoryKnowledgeBase(
        rules=(
            BusinessRule(
                rule_id="R-001",
                term="geçerli sipariş",
                definition="iptal edilmemiş satış",
                sql_fragment="sales.status <> 'cancelled'",
                source="e2e-demo",
                approved=True,
            ),
            BusinessRule(
                rule_id="R-999",
                term="taslak kural",
                definition="dealers.tax_number ile dahili taslak kural",
                source="e2e-demo",
                approved=False,
            ),
        ),
        metrics=(
            MetricDefinition(
                metric_id="net_sales",
                name="net satış",
                synonyms=("satış", "ciro"),
                expression="SUM(sales.total_amount - sales.return_amount)",
                base_table="sales",
                filters=("sales.status <> 'cancelled'",),
                version=1,
            ),
        ),
    )


@dataclass
class E2EHarness:
    """Self-contained opaque-box HTTP E2E harness."""

    app: FastAPI
    client: TestClient
    model: FakeModelAdapter
    db_alpha: SpyDatabaseAdapter
    db_beta: SpyDatabaseAdapter
    registry: ConnectionRegistry
    metrics: MetricsCollector | None
    audit_sink: InMemoryAuditSink
    actors: dict[str, AuthContext]
    bearers: dict[str, str]
    clock: list[datetime] = field(default_factory=list)
    rate_clock: list[float] = field(default_factory=list)

    def headers(self, actor: str) -> dict[str, str]:
        return auth_headers(self.bearers[actor])


def build_e2e_harness(
    tmp_path: Path,
    *,
    responses: Sequence[str] | None = None,
    deployment_mode: DeploymentMode = DeploymentMode.DEVELOPMENT,
    fail_closed_ownership: bool | None = None,
    fail_closed_input_guard: bool = True,
    rate_limit_per_minute: int = 120,
    auth_failure_limit: int = 10,
    max_payload_bytes: int = 16_384,
    include_metrics: bool = True,
    use_hashed_auth: bool = False,
    readiness_probes: dict[str, ReadinessProbe] | None = None,
    connection_owners: dict[str, str | tuple[str, ...]] | None = None,
    approval_ttl_seconds: int = 300,
) -> E2EHarness:
    """Wire a complete offline FastAPI E2E test application over synthetic SQLite DBs."""
    alpha_path = create_alpha_sqlite(tmp_path / f"alpha_{abs(hash(str(tmp_path)))}.sqlite")
    beta_path = create_beta_sqlite(tmp_path / f"beta_{abs(hash(str(tmp_path)))}.sqlite")

    db_alpha = SpyDatabaseAdapter(SQLiteAdapter(alpha_path))
    db_beta = SpyDatabaseAdapter(SQLiteAdapter(beta_path))

    registry = ConnectionRegistry()
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-a",
            tenant_id="t-alpha",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_ALPHA_SQLITE",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=True,
        ),
        lambda _desc: db_alpha,
    )
    registry.register(
        ConnectionDescriptor(
            connection_id="conn-b",
            tenant_id="t-beta",
            dialect=Dialect.SQLITE,
            secret_ref="env:TRSQL_BETA_SQLITE",  # noqa: S106
            allowed_schemas=("main",),
            revision=1,
            enabled=True,
        ),
        lambda _desc: db_beta,
    )

    model: FakeModelAdapter = (
        FakeModelAdapter(list(responses))
        if responses is not None
        else SchemaRoutingFakeModel([ALPHA_GOOD_SQL])
    )
    audit_sink = InMemoryAuditSink()
    metrics_collector = MetricsCollector() if include_metrics else None
    knowledge = build_knowledge_base()

    settings = Settings(
        offline=True,
        deployment_mode=deployment_mode,
        retry=RetrySettings(max_attempts=3),
        validation=ValidationSettings(fail_closed_input_guard=fail_closed_input_guard),
        auth=AuthSettings(rate_limit_per_minute=rate_limit_per_minute),
    )

    pipeline: Pipeline = build_hybrid_pipeline(
        settings=settings,
        database=db_alpha,
        model=model,
        knowledge=knowledge,
        nlp_lexicon=E2E_NLP_LEXICON,
        schema_lexicon=E2E_SCHEMA_LEXICON,
        locations=LOCATIONS,
        audit_sink=audit_sink,
        metrics=metrics_collector,
        today=lambda: TODAY_E2E,
    )

    actors = build_default_actors()
    bearers = {name: make_synthetic_bearer(name) for name in actors}

    if use_hashed_auth:
        hashed_map = {hash_token(bearers[name]): ctx for name, ctx in actors.items()}
        auth_provider: StaticAuthProvider | HashedTokenAuthProvider = HashedTokenAuthProvider(hashed_map)
    else:
        token_map = {bearers[name]: ctx for name, ctx in actors.items()}
        auth_provider = StaticAuthProvider(token_map)

    clock = [datetime(2026, 12, 1, 10, 0, tzinfo=UTC)]
    rate_clock = [1000.0]

    owners = (
        connection_owners
        if connection_owners is not None
        else {"conn-a": ("t-alpha",), "conn-b": ("t-beta",)}
    )

    create_params = inspect.signature(create_app).parameters
    kwargs: dict[str, object] = {
        "auth_settings": settings.auth,
        "rate_limiter": RateLimiter(settings.auth, clock=lambda: rate_clock[0]),
        "connection_owners": owners,
        "max_payload_bytes": max_payload_bytes,
        "metrics": metrics_collector,
        "auth_failure_limiter": RateLimiter(
            limit_per_minute=auth_failure_limit,
            clock=lambda: rate_clock[0],
        ),
        "deployment_mode": deployment_mode,
        "fail_closed_ownership": fail_closed_ownership,
        "readiness_probes": readiness_probes,
        "now": lambda: clock[0],
        "approval_store": ExecutionApprovalStore(ttl_seconds=approval_ttl_seconds),
    }
    if "connection_registry" in create_params:
        kwargs["connection_registry"] = registry
    if "audit_sink" in create_params:
        kwargs["audit_sink"] = audit_sink
    if "knowledge" in create_params:
        kwargs["knowledge"] = knowledge

    app = create_app(pipeline, auth_provider, **kwargs)  # type: ignore[arg-type]
    client = TestClient(app)
    return E2EHarness(
        app=app,
        client=client,
        model=model,
        db_alpha=db_alpha,
        db_beta=db_beta,
        registry=registry,
        metrics=metrics_collector,
        audit_sink=audit_sink,
        actors=actors,
        bearers=bearers,
        clock=clock,
        rate_clock=rate_clock,
    )


@pytest.fixture
def block_outbound_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail immediately if any code opens an outbound network socket (ADR-0002).

    Preserves Python ``asyncio.ProactorEventLoop`` internal Windows ``socketpair()``
    self-pipe while blocking all other ``socket.connect`` calls.
    """
    orig_socketpair = socket.socketpair
    thread_state = threading.local()

    def _guarded_socketpair(*args: object, **kwargs: object) -> tuple[socket.socket, socket.socket]:
        depth = int(getattr(thread_state, "depth", 0))
        thread_state.depth = depth + 1
        try:
            return orig_socketpair(*args, **kwargs)  # type: ignore[arg-type]
        finally:
            thread_state.depth = depth

    def _blocked_connect(self: socket.socket, address: object) -> None:
        if int(getattr(thread_state, "depth", 0)) > 0:
            return socket._orig_trsql_connect(self, address)  # type: ignore[attr-defined]
        raise AssertionError(f"Çevrimdışı ihlali (ADR-0002): dış ağ bağlantısı engellendi -> {address!r}")

    monkeypatch.setattr(socket, "_orig_trsql_connect", socket.socket.connect, raising=False)
    monkeypatch.setattr(socket, "socketpair", _guarded_socketpair)
    monkeypatch.setattr(socket.socket, "connect", _blocked_connect)


@pytest.fixture
def e2e_harness(tmp_path: Path, block_outbound_network: None) -> E2EHarness:
    """Default offline multi-tenant E2E harness."""
    return build_e2e_harness(tmp_path)


@pytest.fixture
def healthy_probes() -> dict[str, ReadinessProbe]:
    """Readiness probe map returning healthy status for all components."""
    return {
        "database": lambda: ComponentHealth(name="database", status=ComponentStatus.OK),
        "model": lambda: ComponentHealth(name="model", status=ComponentStatus.OK),
    }


def make_clear_question(location: str = "Trabzon") -> str:
    """Return a deterministic clear Turkish question."""
    return f"Geçen ay {location}'daki en çok satış yapan beş bayimiz hangileri?"


def make_ambiguous_question() -> str:
    """Return a deterministic ambiguous Turkish question triggering clarification."""
    return "En iyi bayiler hangileri?"


def make_security_question() -> str:
    """Return a deterministic Turkish question referencing denied table/column."""
    return "Çalışanların salaries maaşlarını ve dealers tax_number bilgisini göster."


def find_header_ci(headers: dict[str, str], name: str) -> str | None:
    """Case-insensitive header lookup."""
    target = name.lower()
    for key, val in headers.items():
        if key.lower() == target:
            return val
    return None
