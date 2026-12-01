"""Security tests for V2/F8.02 — Default-deny connection RBAC."""

from __future__ import annotations

import pytest

from backend.auth import ConnectionGrant, ConnectionRbacPolicy
from backend.core.config import DeploymentMode
from backend.core.contracts import AuthContext
from backend.core.errors import AuthorizationError


@pytest.mark.security
def test_v2_f8_02_authorized_role_reaches_matching_connection() -> None:
    """V2-T-F8.02-01: Authorized role within matching tenant accesses allowed connection."""
    policy = ConnectionRbacPolicy(
        [
            ConnectionGrant(
                tenant_id="t-demo",
                connection_id="erp-prod",
                allowed_roles=frozenset({"analyst", "admin"}),
            )
        ]
    )
    analyst = AuthContext(
        user_id="u-1",
        tenant_id="t-demo",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )
    policy.authorize(analyst, "erp-prod", mode=DeploymentMode.PRODUCTION)

    with pytest.raises(AuthorizationError):
        policy.authorize(analyst, "other-db", mode=DeploymentMode.PRODUCTION)


@pytest.mark.security
def test_v2_f8_02_missing_ownership_map_rejected_in_production() -> None:
    """V2-T-F8.02-02: Missing ownership map is rejected in production; dev requires explicit opt-in."""
    analyst = AuthContext(
        user_id="u-1",
        tenant_id="t-demo",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"sales"}),
        max_rows=100,
    )

    unconfigured = ConnectionRbacPolicy(None, allow_unconfigured_dev=True)
    with pytest.raises(AuthorizationError, match="sahiplik haritası"):
        unconfigured.authorize(analyst, "erp-prod", mode=DeploymentMode.PRODUCTION)

    # Only explicit dev opt-in permits unconfigured ownership in dev/test mode
    unconfigured.authorize(analyst, "erp-prod", mode=DeploymentMode.DEVELOPMENT)

    # Without explicit dev opt-in, even dev fails closed
    strict_none = ConnectionRbacPolicy(None, allow_unconfigured_dev=False)
    with pytest.raises(AuthorizationError):
        strict_none.authorize(analyst, "erp-prod", mode=DeploymentMode.DEVELOPMENT)
