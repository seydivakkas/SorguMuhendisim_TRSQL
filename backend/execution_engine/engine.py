from __future__ import annotations

from backend.core.contracts import ApprovedQuery, ExecutionResult
from backend.core.errors import ExecutionError
from backend.core.ports import DatabaseAdapter


class ExecutionEngine:
    def __init__(self, adapter: DatabaseAdapter) -> None:
        self._adapter = adapter

    @property
    def adapter(self) -> DatabaseAdapter:
        return self._adapter

    def run(self, query: ApprovedQuery) -> ExecutionResult:
        if query.dialect is not self._adapter.dialect:
            raise ExecutionError("sorgu diyalekti bağlantı ile uyuşmuyor")
        return self._adapter.execute(query)

    def explain(self, query: ApprovedQuery) -> str:
        if query.dialect is not self._adapter.dialect:
            raise ExecutionError("sorgu diyalekti bağlantı ile uyuşmuyor")
        explain_fn = getattr(self._adapter, "explain", None)
        if not callable(explain_fn):
            inner = getattr(self._adapter, "_inner", None)
            explain_fn = getattr(inner, "explain", None) if inner is not None else None
        if not callable(explain_fn):
            raise ExecutionError("Bu veritabanı bağdaştırıcısı EXPLAIN sorgusunu desteklemiyor.")
        return str(explain_fn(query))
