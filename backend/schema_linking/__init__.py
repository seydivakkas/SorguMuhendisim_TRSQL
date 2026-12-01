"""L3 — Schema Linking Intelligence.

Maps Turkish mentions (``bayi``, ``satış``, ``şehir``) to real tables and
columns of the *scoped* schema, repairs multi-hop join paths, and selects
columns within a token budget (AR-03).
"""

from backend.schema_linking.budget import (
    default_token_counter,
    estimate_schema_tokens,
    estimate_table_tokens,
    select_schema_within_budget,
)
from backend.schema_linking.column_ranker import (
    ColumnLinkEvidence,
    ColumnRanker,
    ColumnRankerWeights,
    ColumnRole,
)
from backend.schema_linking.embedding_cache import (
    ColumnEmbeddingCache,
    ColumnEmbeddingKey,
    ColumnEmbeddingStats,
)
from backend.schema_linking.graph_ranker import (
    RankedJoinEdge,
    RankedSchemaGraph,
    SchemaGraphRanker,
)
from backend.schema_linking.hybrid import (
    BidirectionalLinkResult,
    EmbeddingPort,
    HybridSchemaLinker,
)
from backend.schema_linking.linker import LexiconSchemaLinker
from backend.schema_linking.pruning import (
    PrunedSchema,
    PrunedTableEntry,
    SchemaBudgetExceededError,
    prune_schema_for_query,
)
from backend.schema_linking.roles import (
    RoleAssignment,
    RoleClassificationResult,
    RoleLabel,
    classify_column_roles,
)
from backend.schema_linking.type_ranker import (
    AggOperation,
    SemanticSlotKind,
    TypeCompatibility,
    classify_column_type,
    evaluate_type_compatibility,
    infer_operation_from_question,
    rank_type_compatible_columns,
)

__all__ = [
    "AggOperation",
    "BidirectionalLinkResult",
    "ColumnEmbeddingCache",
    "ColumnEmbeddingKey",
    "ColumnEmbeddingStats",
    "ColumnLinkEvidence",
    "ColumnRanker",
    "ColumnRankerWeights",
    "ColumnRole",
    "EmbeddingPort",
    "HybridSchemaLinker",
    "LexiconSchemaLinker",
    "PrunedSchema",
    "PrunedTableEntry",
    "RankedJoinEdge",
    "RankedSchemaGraph",
    "RoleAssignment",
    "RoleClassificationResult",
    "RoleLabel",
    "SchemaBudgetExceededError",
    "SchemaGraphRanker",
    "SemanticSlotKind",
    "TypeCompatibility",
    "classify_column_roles",
    "classify_column_type",
    "default_token_counter",
    "estimate_schema_tokens",
    "estimate_table_tokens",
    "evaluate_type_compatibility",
    "infer_operation_from_question",
    "prune_schema_for_query",
    "rank_type_compatible_columns",
    "select_schema_within_budget",
]
