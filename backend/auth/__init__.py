"""L1 — Authentication & RBAC.

Public API:
- :class:`StaticAuthProvider` — test/dev provider that maps tokens to contexts.
- :class:`HashedTokenAuthProvider` — SHA-256 constant-time token provider.
- :class:`RolePolicy`, :class:`TokenRecord`, :func:`load_role_policies`,
  :func:`load_token_records`, :func:`load_auth_provider`, :func:`hash_token`,
  :data:`DEFAULT_PII_DENIED_COLUMNS` — role policy and hashed token loaders.
- :func:`scope_schema` — returns the subset of a schema the user may see.

``scope_schema`` runs **before** any other layer sees the schema (ADR-0004),
so the NLP, linking, RAG and model layers can never learn that an
unauthorized table or column exists.
"""

from __future__ import annotations

from backend.auth.attributes import (
    AbacPolicyEngine,
    AbacRequest,
    AbacRule,
    PolicyDecision,
)
from backend.auth.capabilities import derive_capabilities
from backend.auth.connections import ConnectionGrant, ConnectionRbacPolicy
from backend.auth.oidc import OIDCAuthProvider, OIDCConfig
from backend.auth.policies import (
    DEFAULT_PII_DENIED_COLUMNS,
    HashedTokenAuthProvider,
    RolePolicy,
    TokenRecord,
    hash_token,
    load_auth_provider,
    load_role_policies,
    load_token_records,
)
from backend.auth.provider import StaticAuthProvider
from backend.auth.schema_scope import scope_schema_v2
from backend.auth.scoping import scope_schema
from backend.auth.tenant import (
    TenantScope,
    compute_policy_hash,
    resolve_tenant_scope,
    scoped_cache_key,
)

__all__ = [
    "DEFAULT_PII_DENIED_COLUMNS",
    "AbacPolicyEngine",
    "AbacRequest",
    "AbacRule",
    "ConnectionGrant",
    "ConnectionRbacPolicy",
    "HashedTokenAuthProvider",
    "OIDCAuthProvider",
    "OIDCConfig",
    "PolicyDecision",
    "RolePolicy",
    "StaticAuthProvider",
    "TenantScope",
    "TokenRecord",
    "compute_policy_hash",
    "derive_capabilities",
    "hash_token",
    "load_auth_provider",
    "load_role_policies",
    "load_token_records",
    "resolve_tenant_scope",
    "scope_schema",
    "scope_schema_v2",
    "scoped_cache_key",
]
