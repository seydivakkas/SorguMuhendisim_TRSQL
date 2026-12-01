"""L5 — SQL Generator: calls a ``ModelAdapter`` or deterministic compiler and
extracts a single SQL candidate. Every candidate remains untrusted until L6."""

from backend.sql_generator.compiler import (
    CompiledCandidate,
    DialectCompilationError,
    compile_relational_tree,
    sort_spec,
)
from backend.sql_generator.generator import SQLGenerator, extract_sql, extract_sql_and_reasoning

__all__ = [
    "CompiledCandidate",
    "DialectCompilationError",
    "SQLGenerator",
    "compile_relational_tree",
    "extract_sql",
    "extract_sql_and_reasoning",
    "sort_spec",
]
