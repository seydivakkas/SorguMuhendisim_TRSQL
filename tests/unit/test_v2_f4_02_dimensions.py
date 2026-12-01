"""Tests for V2/F4.02 — Dimension registry, hierarchies, cycles, and RBAC."""

from __future__ import annotations

import pytest

from backend.core.contracts import AuthContext
from backend.core.errors import AuthorizationError
from backend.semantic_layer import DimensionLevel, DimensionRegistry, DimensionSpec


def test_v2_f4_02_city_to_region_hierarchy_and_authorized_lookup() -> None:
    """V2-T-F4.02-01: Valid city -> region hierarchy resolves cleanly for authorized user."""
    geo = DimensionSpec(
        tenant_id="t-demo",
        dimension_id="geography",
        name="Coğrafya",
        base_table="dealers",
        grain_column="dealers.dealer_id",
        levels=(
            DimensionLevel(level_id="city", column="dealers.city", parent_level="region"),
            DimensionLevel(level_id="region", column="dealers.region", parent_level=None),
        ),
        permitted_filters=("dealers.city", "dealers.region"),
    )
    assert geo.hierarchy_path("city") == ("city", "region")

    reg = DimensionRegistry([geo])
    analyst = AuthContext(
        user_id="u-1",
        tenant_id="t-demo",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"dealers", "sales"}),
        max_rows=100,
    )
    resolved = reg.resolve_for_auth("geography", analyst)
    assert resolved.dimension_id == "geography"


def test_v2_f4_02_rejects_hierarchy_cycles_and_unauthorized_dimension() -> None:
    """V2-T-F4.02-02: Cyclic hierarchies and unauthorized dimension access are rejected."""
    with pytest.raises(ValueError, match="döngü"):
        DimensionSpec(
            tenant_id="t-demo",
            dimension_id="bad_geo",
            name="Döngülü Boyut",
            base_table="dealers",
            grain_column="dealers.dealer_id",
            levels=(
                DimensionLevel(level_id="city", column="dealers.city", parent_level="region"),
                DimensionLevel(level_id="region", column="dealers.region", parent_level="city"),
            ),
        )

    restricted = DimensionSpec(
        tenant_id="t-demo",
        dimension_id="hr_department",
        name="İK Departman",
        base_table="salaries",
        grain_column="salaries.emp_id",
        levels=(DimensionLevel(level_id="dept", column="salaries.dept"),),
        allowed_roles=frozenset({"hr_admin"}),
    )
    reg = DimensionRegistry([restricted])
    analyst = AuthContext(
        user_id="u-1",
        tenant_id="t-demo",
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"dealers", "sales"}),
        max_rows=100,
    )
    with pytest.raises(AuthorizationError):
        reg.resolve_for_auth("hr_department", analyst)
