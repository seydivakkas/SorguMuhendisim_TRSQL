"""Tests for V2/F2.11 window function planner with tie preservation and frame/dialect safety."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.auth import scope_schema_v2
from backend.core import (
    AuthContext,
    ColumnInfo,
    ColumnRef,
    Dialect,
    QualifiedTable,
    SchemaSnapshotV2,
    SortDirection,
    SortSpec,
    compute_schema_hash_v2,
)
from backend.query_planner import WindowFrameSpec, plan_window_function


def _scoped() -> object:
    orders = QualifiedTable(
        schema_name="sales",
        table_name="orders",
        qualified_name="sales.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="city", data_type="TEXT", nullable=False),
            ColumnInfo(name="amount", data_type="DECIMAL(12,2)", nullable=False),
        ),
    )
    snap = SchemaSnapshotV2(
        connection_id="conn-erp",
        tenant_id="tenant-acme",
        dialect=Dialect.POSTGRES,
        tables=(orders,),
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, (orders,)),
        captured_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    auth = AuthContext(
        user_id="u-1",
        tenant_id="tenant-acme",
        roles=("analyst",),
        allowed_tables=("sales.orders",),
    )
    return scope_schema_v2(snap, auth)


def test_v2_t_f2_11_01_rank_preserves_ties() -> None:
    """V2-T-F2.11-01: RANK window preserves ties and specifies partition & order."""
    scoped = _scoped()
    spec = plan_window_function(
        func="RANK",
        alias="city_rank",
        partition_by=(ColumnRef(table="sales.orders", column="city"),),
        order_by=(
            SortSpec(column=ColumnRef(table="sales.orders", column="amount"), direction=SortDirection.DESC),
        ),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert spec.preserves_ties is True
    assert spec.requires_clarification is False


def test_v2_t_f2_11_02_ambiguous_frame_or_unsupported_dialect_abstains() -> None:
    """V2-T-F2.11-02: Missing frame on ordered SUM or unsupported GROUPS on SQLite abstains."""
    scoped = _scoped()

    missing_frame = plan_window_function(
        func="SUM",
        alias="running_total",
        target_column=ColumnRef(table="sales.orders", column="amount"),
        order_by=(
            SortSpec(column=ColumnRef(table="sales.orders", column="id"), direction=SortDirection.ASC),
        ),
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert missing_frame.requires_clarification is True

    unsupported_sqlite = plan_window_function(
        func="SUM",
        alias="group_sum",
        target_column=ColumnRef(table="sales.orders", column="amount"),
        order_by=(
            SortSpec(column=ColumnRef(table="sales.orders", column="id"), direction=SortDirection.ASC),
        ),
        frame=WindowFrameSpec(unit="GROUPS", start_bound="UNBOUNDED PRECEDING", end_bound="CURRENT ROW"),
        dialect=Dialect.SQLITE,
        scoped=scoped,  # type: ignore[arg-type]
    )
    assert unsupported_sqlite.requires_clarification is True
