"""Tests for V2/F7.03 controlled multi-turn plan revision and stale policy/schema rejection."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.auth import compute_policy_hash, scope_schema_v2
from backend.core import (
    AuthContext,
    AuthorizationError,
    ColumnInfo,
    ColumnRef,
    Dialect,
    FilterNode,
    FilterPredicate,
    QualifiedTable,
    RelationalTree,
    ScanNode,
    SchemaSnapshotV2,
    compute_schema_hash_v2,
)
from backend.query_planner import (
    compile_typed_logical_plan,
    ensure_revision_fresh,
    revise_logical_plan,
)


def _snapshot(include_extra: bool = False) -> SchemaSnapshotV2:
    cols = [
        ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
        ColumnInfo(name="city", data_type="TEXT", nullable=False),
        ColumnInfo(name="order_date", data_type="DATE", nullable=False),
        ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
    ]
    if include_extra:
        cols.append(ColumnInfo(name="channel", data_type="TEXT", nullable=False))
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=tuple(cols),
    )
    return SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(orders,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (orders,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )


def test_v2_t_f7_03_01_temporal_update_preserves_dimension_filters() -> None:
    """V2-T-F7.03-01: Updating temporal filter keeps city filter intact and marks L6 revalidation."""
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    scoped = scope_schema_v2(_snapshot(), auth)
    policy_hash = compute_policy_hash(auth)

    tree = RelationalTree(
        root_id="filter",
        nodes=(
            ScanNode(node_id="scan", qualified_table="sales.orders"),
            FilterNode(
                node_id="filter",
                child_id="scan",
                predicates=(
                    FilterPredicate(
                        left=ColumnRef(table="sales.orders", column="city"),
                        op="=",
                        right_literal="Ankara",
                    ),
                    FilterPredicate(
                        left=ColumnRef(table="sales.orders", column="order_date"),
                        op=">=",
                        right_literal="2026-01-01",
                    ),
                ),
            ),
        ),
    )
    base_plan = compile_typed_logical_plan(plan_id="p-1", tree=tree, scoped=scoped)

    new_temporal = FilterPredicate(
        left=ColumnRef(table="sales.orders", column="order_date"),
        op=">=",
        right_literal="2026-04-01",
    )
    revision = revise_logical_plan(
        base_plan,
        base_policy_hash=policy_hash,
        current_policy_hash=policy_hash,
        current_scoped=scoped,
        replace_temporal_predicates=(new_temporal,),
    )

    ensure_revision_fresh(revision)
    assert revision.requires_reauthorization is False
    assert revision.requires_l6_revalidation is True
    assert len(revision.preserved_filters) == 1
    assert revision.preserved_filters[0].right_literal == "Ankara"
    filter_node = revision.revised_plan.tree.node("filter")
    assert isinstance(filter_node, FilterNode)
    values = {p.right_literal for p in filter_node.predicates}
    assert values == {"Ankara", "2026-04-01"}


def test_v2_t_f7_03_02_stale_policy_or_schema_requires_reauthorization() -> None:
    """V2-T-F7.03-02: Stale policy hash or schema drift forces reauthorization."""
    auth_v1 = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    auth_v2 = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("viewer",),
        allowed_tables=("sales.orders",),
    )
    scoped_v1 = scope_schema_v2(_snapshot(include_extra=False), auth_v1)
    scoped_v2 = scope_schema_v2(_snapshot(include_extra=True), auth_v1)

    tree = RelationalTree(
        root_id="scan",
        nodes=(ScanNode(node_id="scan", qualified_table="sales.orders", columns=("id", "city")),),
    )
    base_plan = compile_typed_logical_plan(plan_id="p-1", tree=tree, scoped=scoped_v1)

    stale_policy_rev = revise_logical_plan(
        base_plan,
        base_policy_hash=compute_policy_hash(auth_v1),
        current_policy_hash=compute_policy_hash(auth_v2),
        current_scoped=scoped_v1,
    )
    assert stale_policy_rev.requires_reauthorization is True
    with pytest.raises(AuthorizationError):
        ensure_revision_fresh(stale_policy_rev)

    with pytest.raises(AuthorizationError):
        revise_logical_plan(
            base_plan,
            base_policy_hash=compute_policy_hash(auth_v1),
            current_policy_hash=compute_policy_hash(auth_v1),
            current_scoped=scoped_v2,
            fail_on_stale=True,
        )
