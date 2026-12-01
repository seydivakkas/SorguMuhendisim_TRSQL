"""Default-deny connection-level RBAC allowlist (V2/F8.02)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from backend.core.config import DeploymentMode
from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError


class ConnectionGrant(Contract):
    """Explicit tenant/role/user grant authorizing access to a database connection."""

    tenant_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    allowed_roles: frozenset[str] = Field(min_length=1)
    allowed_users: frozenset[str] = frozenset()


class ConnectionRbacPolicy:
    """Default-deny connection RBAC evaluator; production rejects missing ownership maps."""

    def __init__(
        self,
        grants: Sequence[ConnectionGrant] | None,
        *,
        allow_unconfigured_dev: bool = False,
    ) -> None:
        self._unconfigured = grants is None
        self._allow_unconfigured_dev = allow_unconfigured_dev
        self._by_key: dict[tuple[str, str], list[ConnectionGrant]] = {}
        if grants is not None:
            for g in grants:
                self._by_key.setdefault((g.tenant_id, g.connection_id), []).append(g)

    def authorize(
        self,
        auth: AuthContext,
        connection_id: str,
        *,
        mode: DeploymentMode = DeploymentMode.PRODUCTION,
    ) -> None:
        """Authorize ``auth`` for ``connection_id`` or raise ``AuthorizationError``."""
        if self._unconfigured:
            if mode in (DeploymentMode.DEVELOPMENT, DeploymentMode.TEST) and self._allow_unconfigured_dev:
                return
            raise AuthorizationError(
                "Bağlantı sahiplik haritası tanımlı değil; erişim varsayılan olarak reddedildi."
            )

        grants = self._by_key.get((auth.tenant_id, connection_id), [])
        if not grants:
            raise AuthorizationError("Bu veritabanı bağlantısına erişim yetkiniz yok.")

        for grant in grants:
            role_match = bool(auth.roles & grant.allowed_roles)
            user_match = (not grant.allowed_users) or (auth.user_id in grant.allowed_users)
            if role_match and user_match:
                return

        raise AuthorizationError("Bu veritabanı bağlantısı için rol veya kullanıcı yetkiniz yok.")


__all__ = ["ConnectionGrant", "ConnectionRbacPolicy"]
