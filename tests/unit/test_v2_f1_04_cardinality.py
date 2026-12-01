"""Tests for V2/F1.04 evidence-based cardinality analysis."""

from __future__ import annotations

from datetime import UTC, datetime

from backend.core import (
    ColumnInfo,
    Dialect,
    GroupedForeignKey,
    QualifiedTable,
    SchemaSnapshotV2,
    UniqueConstraintSpec,
    compute_schema_hash_v2,
)
from backend.schema_intelligence import (
    RelationCardinality,
    analyze_cardinality,
)


def _snapshot(tables: tuple[QualifiedTable, ...]) -> SchemaSnapshotV2:
    return SchemaSnapshotV2(
        connection_id="conn-card",
        tenant_id="tenant-a",
        dialect=Dialect.POSTGRES,
        tables=tables,
        schema_hash=compute_schema_hash_v2(Dialect.POSTGRES, tables),
        captured_at=datetime(2026, 5, 1, 12, 0, tzinfo=UTC),
    )


def test_v2_t_f1_04_01_composite_fk_grouped_and_distinguishes_one_to_one_vs_many_to_one() -> None:
    """V2-T-F1.04-01: Composite FKs stay grouped; 1:1 requires NOT-NULL unique/PK evidence."""
    parents = QualifiedTable(
        schema_name="erp",
        table_name="tenants",
        qualified_name="erp.tenants",
        columns=(
            ColumnInfo(name="org_id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="branch_id", data_type="INTEGER", nullable=False, is_primary_key=True),
        ),
    )
    settings_one_to_one = QualifiedTable(
        schema_name="erp",
        table_name="tenant_settings",
        qualified_name="erp.tenant_settings",
        columns=(
            ColumnInfo(name="org_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="branch_id", data_type="INTEGER", nullable=False),
        ),
        unique_constraints=(
            UniqueConstraintSpec(constraint_name="uq_settings_tenant", columns=("org_id", "branch_id")),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_settings_tenant",
                columns=("org_id", "branch_id"),
                ref_table="erp.tenants",
                ref_columns=("org_id", "branch_id"),
            ),
        ),
    )
    orders_many_to_one = QualifiedTable(
        schema_name="erp",
        table_name="orders",
        qualified_name="erp.orders",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="org_id", data_type="INTEGER", nullable=False),
            ColumnInfo(name="branch_id", data_type="INTEGER", nullable=False),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_orders_tenant",
                columns=("org_id", "branch_id"),
                ref_table="erp.tenants",
                ref_columns=("org_id", "branch_id"),
            ),
        ),
    )

    evidences = analyze_cardinality(_snapshot((parents, settings_one_to_one, orders_many_to_one)))
    assert len(evidences) == 2

    by_name = {e.constraint_name: e for e in evidences}
    assert by_name["fk_settings_tenant"].from_columns == ("org_id", "branch_id")
    assert by_name["fk_settings_tenant"].cardinality == RelationCardinality.ONE_TO_ONE
    assert by_name["fk_orders_tenant"].from_columns == ("org_id", "branch_id")
    assert by_name["fk_orders_tenant"].cardinality == RelationCardinality.MANY_TO_ONE


def test_v2_t_f1_04_02_nullable_or_unproven_fk_never_guesses_one_to_one() -> None:
    """V2-T-F1.04-02: Nullable source unique FK or non-unique target never becomes 1:1."""
    users = QualifiedTable(
        schema_name="app",
        table_name="users",
        qualified_name="app.users",
        columns=(ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),),
    )
    nullable_profile = QualifiedTable(
        schema_name="app",
        table_name="profiles",
        qualified_name="app.profiles",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="user_id", data_type="INTEGER", nullable=True),
        ),
        unique_constraints=(UniqueConstraintSpec(constraint_name="uq_prof_user", columns=("user_id",)),),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_prof_user",
                columns=("user_id",),
                ref_table="app.users",
                ref_columns=("id",),
            ),
        ),
    )
    weak_target = QualifiedTable(
        schema_name="app",
        table_name="logs",
        qualified_name="app.logs",
        columns=(
            ColumnInfo(name="id", data_type="INTEGER", nullable=False, is_primary_key=True),
            ColumnInfo(name="code", data_type="TEXT", nullable=False),
        ),
        grouped_foreign_keys=(
            GroupedForeignKey(
                constraint_name="fk_logs_missing",
                columns=("code",),
                ref_table="app.missing_table",
                ref_columns=("code",),
            ),
        ),
    )

    evidences = analyze_cardinality(_snapshot((users, nullable_profile, weak_target)))
    by_name = {e.constraint_name: e for e in evidences}
    assert by_name["fk_prof_user"].cardinality == RelationCardinality.MANY_TO_ONE
    assert by_name["fk_logs_missing"].cardinality == RelationCardinality.UNKNOWN
