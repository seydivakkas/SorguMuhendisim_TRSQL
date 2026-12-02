from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.core.config import ExecutionSettings
from backend.core.contracts import ApprovedQuery, AuthContext, Dialect, ValidationReport, Verdict
from backend.core.errors import SecurityViolation

_FORBIDDEN_NODES: tuple[type[exp.Expression], ...] = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Command",
        "Merge", "TruncateTable", "Into", "Pragma", "Grant", "Transaction",
        "Commit", "Rollback", "Set", "Use", "Copy", "LoadData", "Attach",
        "Detach", "Lock",
    )
    if hasattr(exp, name)
)  # fmt: skip


class PolicyEngine:
    """Enforces row caps, timeouts, and read-only query invariants before execution."""

    def __init__(self, settings: ExecutionSettings | None = None) -> None:
        self._settings = settings or ExecutionSettings()

    def approve(self, report: ValidationReport, auth: AuthContext) -> ApprovedQuery:
        if report.verdict is not Verdict.APPROVED:
            raise SecurityViolation("onaylanmamış sorgu yürütülemez")

        dialect = report.candidate.dialect
        cap = min(auth.max_rows, self._settings.max_rows)
        try:
            statements = [s for s in sqlglot.parse(report.candidate.sql, read=dialect.value) if s is not None]
        except (ParseError, TokenError) as exc:
            raise SecurityViolation("onaylanan sorgu ayrıştırılamadı") from exc

        if len(statements) != 1:
            raise SecurityViolation("yalnızca tek bir SELECT sorgusuna izin verilir")

        tree = statements[0]
        outer_limit = self._existing_limit(tree) if isinstance(tree, exp.Query) else None
        while isinstance(tree, exp.Subquery) and tree.this is not None:
            tree = tree.this
            if outer_limit is None and isinstance(tree, exp.Query):
                outer_limit = self._existing_limit(tree)

        if not isinstance(tree, exp.Query):
            raise SecurityViolation("yalnızca SELECT sorgularına izin verilir")

        for node in tree.walk():
            if isinstance(node, _FORBIDDEN_NODES):
                raise SecurityViolation("izin verilmeyen SQL düğümü")

        inner_limit = self._existing_limit(tree)
        candidates = [x for x in (outer_limit, inner_limit) if x is not None and x >= 0]
        target_limit = min([cap, *candidates]) if candidates else cap
        limited_tree = tree.limit(target_limit)
        probe_sql = tree.limit(cap + 1).sql(dialect=dialect.value) if target_limit == cap else None

        return ApprovedQuery(
            sql=limited_tree.sql(dialect=dialect.value),
            dialect=dialect,
            report=report,
            max_rows=cap,
            timeout_ms=self._settings.timeout_ms,
            auth=auth,
            probe_sql=probe_sql,
        )

    @staticmethod
    def _existing_limit(tree: exp.Query) -> int | None:
        limit = tree.args.get("limit")
        if (
            isinstance(limit, exp.Limit)
            and isinstance(limit.expression, exp.Literal)
            and not limit.expression.is_string
        ):
            try:
                return int(limit.expression.this)
            except ValueError:
                return None
        if isinstance(limit, exp.Fetch):
            count = limit.args.get("count")
            if isinstance(count, exp.Literal) and not count.is_string:
                try:
                    return int(count.this)
                except ValueError:
                    return None
        return None


def build_drilldown_sql(
    *,
    table_name: str,
    column_name: str,
    filter_value: str | None = None,
    dialect: Dialect = Dialect.POSTGRES,
) -> str:
    """Build a parameterized AST-safe SELECT drilldown query via SQLGlot (never string concat)."""
    col_expr = exp.column(column_name, quoted=True)
    count_alias = exp.alias_(exp.Count(this=exp.Star()), "record_count")
    query = (
        exp.select(col_expr, count_alias)
        .from_(exp.table_(table_name, quoted=True))
        .group_by(col_expr)
        .order_by(exp.Ordered(this=exp.column("record_count"), desc=True))
    )
    if filter_value is not None and filter_value.strip():
        query = query.where(exp.EQ(this=col_expr, expression=exp.Literal.string(filter_value.strip())))
    return query.sql(dialect=dialect.value)


def extract_sql_table_names(sql: str, dialect: Dialect) -> tuple[str, ...]:
    """Extract normalized table references from ``sql`` (excluding CTE aliases)."""
    stripped = sql.strip()
    if not stripped:
        return ()
    try:
        statements = [s for s in sqlglot.parse(stripped, read=dialect.value) if s is not None]
    except (ParseError, TokenError) as exc:
        raise SecurityViolation("SQL tablo çıkarımı başarısız; geçersiz sözdizimi.") from exc
    if len(statements) != 1:
        raise SecurityViolation("Yalnızca tek bir SQL ifadesine izin verilir.")

    tree = statements[0]
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}
    tables: list[str] = []
    seen: set[str] = set()
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, (exp.Identifier, str)) and not table.name:
            continue
        name = table.name.lower()
        if not name:
            continue
        qualifier = (table.db or "").lower()
        catalog = (table.catalog or "").lower()
        if name in cte_names and not qualifier and not catalog:
            continue
        full_name = ".".join(p for p in (catalog, qualifier, name) if p)
        if full_name not in seen:
            seen.add(full_name)
            tables.append(full_name)
    return tuple(tables)
