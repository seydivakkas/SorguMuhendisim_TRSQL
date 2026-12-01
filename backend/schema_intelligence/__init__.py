"""Schema intelligence: a graph view of a (scoped) schema.

Builds an undirected PK/FK graph, finds multi-hop Steiner join paths that
connect a set of tables, inspects k-hop FK neighborhoods, diffs snapshots,
builds RBAC-scoped data dictionaries, and analyzes FK cardinality.
"""

from backend.schema_intelligence.cardinality import (
    RelationCardinality,
    RelationDirection,
    RelationEvidence,
    analyze_cardinality,
)
from backend.schema_intelligence.dictionary import (
    DataDictionary,
    DataDictionaryEntry,
    build_data_dictionary,
)
from backend.schema_intelligence.diff import (
    ColumnChange,
    ConstraintChange,
    SchemaDiff,
    diff_snapshots,
)
from backend.schema_intelligence.graph import SchemaGraph

__all__ = [
    "ColumnChange",
    "ConstraintChange",
    "DataDictionary",
    "DataDictionaryEntry",
    "RelationCardinality",
    "RelationDirection",
    "RelationEvidence",
    "SchemaDiff",
    "SchemaGraph",
    "analyze_cardinality",
    "build_data_dictionary",
    "diff_snapshots",
]
