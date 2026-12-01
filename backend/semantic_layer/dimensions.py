"""Enterprise dimension & hierarchy registry with cycle and RBAC checks (V2/F4.02)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field, model_validator

from backend.core.contracts import AuthContext, Contract
from backend.core.errors import AuthorizationError, ConfigError


class DimensionLevel(Contract):
    """Single level within a dimension hierarchy (e.g., ``city`` -> ``region``)."""

    level_id: str = Field(min_length=1)
    column: str = Field(min_length=1)
    parent_level: str | None = None


class DimensionSpec(Contract):
    """Acyclic dimension specification with grain, FK targets, and RBAC bounds."""

    tenant_id: str = Field(min_length=1)
    dimension_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    base_table: str = Field(min_length=1)
    grain_column: str = Field(min_length=1)
    levels: tuple[DimensionLevel, ...] = Field(min_length=1)
    fk_targets: tuple[str, ...] = ()
    permitted_filters: tuple[str, ...] = ()
    allowed_roles: frozenset[str] = frozenset()

    @model_validator(mode="after")
    def _validate_acyclic_hierarchy(self) -> DimensionSpec:
        by_id: dict[str, DimensionLevel] = {}
        for lvl in self.levels:
            if lvl.level_id in by_id:
                raise ValueError(f"Tekrarlanan boyut seviyesi: {lvl.level_id}")
            by_id[lvl.level_id] = lvl

        for lvl in self.levels:
            if lvl.parent_level is not None and lvl.parent_level not in by_id:
                raise ValueError(
                    f"Boyut seviyesi '{lvl.level_id}' tanımsız üst seviyeye işaret ediyor: {lvl.parent_level}"
                )

        # Detect any cycle along parent_level pointers
        for lvl in self.levels:
            visiting: set[str] = set()
            cursor: str | None = lvl.level_id
            while cursor is not None:
                if cursor in visiting:
                    raise ValueError(
                        f"Boyut hiyerarşisinde döngü tespit edildi ({self.dimension_id}): {cursor}"
                    )
                visiting.add(cursor)
                cursor = by_id[cursor].parent_level
        return self

    def hierarchy_path(self, start_level_id: str) -> tuple[str, ...]:
        """Return ordered roll-up path from ``start_level_id`` to the root level."""
        by_id = {lvl.level_id: lvl for lvl in self.levels}
        if start_level_id not in by_id:
            raise ConfigError(f"Boyut seviyesi bulunamadı: {start_level_id}")
        path: list[str] = []
        cursor: str | None = start_level_id
        while cursor is not None:
            path.append(cursor)
            cursor = by_id[cursor].parent_level
        return tuple(path)


class DimensionRegistry:
    """Tenant- and RBAC-enforcing registry of :class:`DimensionSpec` objects."""

    def __init__(self, dimensions: Sequence[DimensionSpec] = ()) -> None:
        self._by_key: dict[tuple[str, str], DimensionSpec] = {}
        for dim in dimensions:
            self.register(dim)

    def register(self, spec: DimensionSpec) -> None:
        key = (spec.tenant_id, spec.dimension_id)
        if key in self._by_key:
            raise ConfigError(f"Boyut zaten kayıtlı: {spec.tenant_id}/{spec.dimension_id}")
        self._by_key[key] = spec

    def resolve_for_auth(self, dimension_id: str, auth: AuthContext) -> DimensionSpec:
        """Return ``DimensionSpec`` only if ``auth`` belongs to tenant and is authorized."""
        spec = self._by_key.get((auth.tenant_id, dimension_id))
        if spec is None:
            raise AuthorizationError(f"Boyut bulunamadı veya bu kiracı için yetkili değil: {dimension_id}")
        if spec.base_table.lower() not in auth.allowed_tables:
            raise AuthorizationError(f"Boyut tablosuna erişim yetkiniz yok: {dimension_id}")
        if spec.allowed_roles and not (auth.roles & spec.allowed_roles):
            raise AuthorizationError(f"Bu boyut için rol yetkiniz yok: {dimension_id}")
        return spec


__all__ = ["DimensionLevel", "DimensionRegistry", "DimensionSpec"]
