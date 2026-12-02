"""L6 — Policy Engine: the only producer of :class:`ApprovedQuery`.

Takes an APPROVED validation report, applies row limits and timeouts from
the user's context and settings, and returns the immutable query object
that the execution engine accepts.
"""

from backend.policy_engine.disclosure import (
    DisclosureDecision,
    DisclosureGuard,
    DisclosurePolicy,
)
from backend.policy_engine.engine import PolicyEngine, build_drilldown_sql, extract_sql_table_names
from backend.policy_engine.export import (
    DataClassification,
    ExportFormat,
    ExportGrant,
    ExportPolicyEnforcer,
    ExportRequest,
)
from backend.policy_engine.quota import DbCostQuotaError, enforce_db_cost_quota

__all__ = [
    "DataClassification",
    "DbCostQuotaError",
    "DisclosureDecision",
    "DisclosureGuard",
    "DisclosurePolicy",
    "ExportFormat",
    "ExportGrant",
    "ExportPolicyEnforcer",
    "ExportRequest",
    "PolicyEngine",
    "build_drilldown_sql",
    "enforce_db_cost_quota",
    "extract_sql_table_names",
]
